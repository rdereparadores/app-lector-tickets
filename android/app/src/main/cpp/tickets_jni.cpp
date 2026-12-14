// Puente entre Kotlin y llama.cpp.
//
// Kotlin no puede llamar a C++ directamente: lo hace a través de JNI. Cada
// función `Java_<paquete>_<clase>_<método>` de este fichero es la otra mitad de
// un `external fun` de LlamaBridge.kt.
//
// Operaciones: preparar los motores de cálculo, listarlos, cargar el modelo y el
// proyector, leer un ticket y liberar.
//
// Solo se usa la interfaz pública de llama.cpp (llama.h, mtmd.h, ggml-backend.h),
// porque la biblioteca viene ya compilada.

#include <android/log.h>
#include <jni.h>

#include <atomic>
#include <chrono>
#include <cmath>
#include <cstdlib>
#include <string>
#include <vector>

#include "ggml-backend.h"
#include "llama.h"
#include "mtmd-helper.h"
#include "mtmd.h"

#define TAG "tickets-jni"
#define LOGI(...) __android_log_print(ANDROID_LOG_INFO, TAG, __VA_ARGS__)
#define LOGE(...) __android_log_print(ANDROID_LOG_ERROR, TAG, __VA_ARGS__)

namespace {

// Todo lo que vive mientras el modelo está cargado.
struct Engine {
    llama_model * model = nullptr;
    llama_context * lctx = nullptr;
    mtmd_context * mctx = nullptr;
    // Motor de la GPU abierto a mano (ver nativeLoad). nullptr en los demás modos.
    ggml_backend_t gpu = nullptr;
    int n_batch = 0;
    // Medidas de la última lectura, en este orden:
    // ms de imagen + instrucción, ms de generación, tokens de entrada, tokens generados.
    double timings[4] = {0, 0, 0, 0};
};

std::atomic<bool> g_cancel{false};

double now_ms() {
    using namespace std::chrono;
    return duration<double, std::milli>(steady_clock::now().time_since_epoch()).count();
}

void throw_java(JNIEnv * env, const std::string & message) {
    LOGE("%s", message.c_str());
    env->ThrowNew(env->FindClass("java/lang/IllegalStateException"), message.c_str());
}

std::string to_string(JNIEnv * env, jstring text) {
    const char * chars = env->GetStringUTFChars(text, nullptr);
    std::string out(chars);
    env->ReleaseStringUTFChars(text, chars);
    return out;
}

// llama.cpp escribe mucho; al registro de Android solo pasan avisos y errores.
void log_callback(ggml_log_level level, const char * text, void *) {
    if (level == GGML_LOG_LEVEL_ERROR) {
        __android_log_print(ANDROID_LOG_ERROR, TAG, "%s", text);
    } else if (level == GGML_LOG_LEVEL_WARN) {
        __android_log_print(ANDROID_LOG_WARN, TAG, "%s", text);
    }
}

// Primer motor de cálculo cuyo nombre empieza por `prefix` ("GPUOpenCL", "HTP"), o nullptr.
ggml_backend_dev_t find_device(const char * prefix) {
    const std::string wanted(prefix);
    for (size_t i = 0; i < ggml_backend_dev_count(); i++) {
        ggml_backend_dev_t device = ggml_backend_dev_get(i);
        if (std::string(ggml_backend_dev_name(device)).rfind(wanted, 0) == 0) return device;
    }
    return nullptr;
}

std::string token_text(const llama_vocab * vocab, llama_token token) {
    char buffer[256];
    const int32_t length = llama_token_to_piece(vocab, token, buffer, sizeof(buffer), 0, false);
    return length > 0 ? std::string(buffer, length) : std::string();
}

// Elige el siguiente token: el más probable que la gramática admita.
//
// Preguntar a la gramática por los 150 000 tokens del vocabulario en cada paso es lento.
// Casi siempre el más probable ya es válido, así que se le pregunta solo por ese; el
// vocabulario entero se recorre únicamente cuando lo rechaza. Es lo que hace llama.cpp.
llama_token pick_token(llama_context * lctx, const llama_vocab * vocab, llama_sampler * rules) {
    const float * logits = llama_get_logits_ith(lctx, -1);
    const int n_vocab = llama_vocab_n_tokens(vocab);
    llama_token best = 0;
    for (llama_token id = 1; id < n_vocab; id++) {
        if (logits[id] > logits[best]) best = id;
    }
    if (rules == nullptr) return best;

    llama_token_data single = {best, logits[best], 0.0f};
    llama_token_data_array one = {&single, 1, -1, false};
    llama_sampler_apply(rules, &one); // a los rechazados les pone -infinito
    if (single.logit == -INFINITY) {
        std::vector<llama_token_data> all(n_vocab);
        for (llama_token id = 0; id < n_vocab; id++) all[id] = {id, logits[id], 0.0f};
        llama_token_data_array every = {all.data(), all.size(), -1, false};
        llama_sampler_apply(rules, &every);
        best = all[0].id;
        float top = all[0].logit;
        for (size_t i = 1; i < every.size; i++) {
            if (all[i].logit > top) {
                top = all[i].logit;
                best = all[i].id;
            }
        }
    }
    llama_sampler_accept(rules, best); // la gramática avanza con el token elegido
    return best;
}

void free_engine(Engine * engine) {
    if (engine == nullptr) return;
    if (engine->mctx) mtmd_free(engine->mctx);
    if (engine->lctx) llama_free(engine->lctx);
    if (engine->model) llama_model_free(engine->model);
    if (engine->gpu) ggml_backend_free(engine->gpu);
    delete engine;
}

} // namespace

extern "C" {

// Se llama una vez, antes que nada. `lib_dir` es la carpeta donde Android deja las
// bibliotecas de la app: de ahí carga la NPU su mitad del código (libggml-htp-*.so).
JNIEXPORT void JNICALL Java_com_proyectoaap_tickets_llm_LlamaBridge_nativeInit(
        JNIEnv * env, jobject, jstring lib_dir) {
    const std::string dir = to_string(env, lib_dir);
    setenv("GGML_HEXAGON_LIBHTP_DIR", dir.c_str(), 1);
    setenv("ADSP_LIBRARY_PATH", dir.c_str(), 1);
    llama_log_set(log_callback, nullptr);
    mtmd_helper_log_set(log_callback, nullptr);
    llama_backend_init();
}

// Motores de cálculo que ve llama.cpp en este móvil, uno por línea: "nombre\tdescripción".
JNIEXPORT jstring JNICALL Java_com_proyectoaap_tickets_llm_LlamaBridge_nativeDevices(JNIEnv * env, jobject) {
    std::string out;
    for (size_t i = 0; i < ggml_backend_dev_count(); i++) {
        ggml_backend_dev_t device = ggml_backend_dev_get(i);
        out += ggml_backend_dev_name(device);
        out += "\t";
        out += ggml_backend_dev_description(device);
        out += "\n";
    }
    return env->NewStringUTF(out.c_str());
}

// `accelerator`: 0 CPU, 1 GPU, 2 NPU.
JNIEXPORT jlong JNICALL Java_com_proyectoaap_tickets_llm_LlamaBridge_nativeLoad(
        JNIEnv * env, jobject, jstring model_path, jstring mmproj_path, jint n_threads, jint n_ctx,
        jint accelerator) {
    // Dónde corre cada mitad:
    // - CPU: todo en el procesador.
    // - GPU: solo el proyector de imagen. El modelo de texto en OpenCL da valores sin
    //   sentido en cuanto entran los tokens de la imagen, así que se queda en CPU.
    // - NPU: proyector y modelo de texto.
    ggml_backend_dev_t text_device = nullptr;
    ggml_backend_dev_t vision_device = nullptr;
    if (accelerator == 1) {
        vision_device = find_device("GPUOpenCL");
    } else if (accelerator == 2) {
        text_device = vision_device = find_device("HTP");
    }
    if (accelerator != 0 && vision_device == nullptr) {
        throw_java(env, "este móvil no tiene ese acelerador");
        return 0;
    }

    auto * engine = new Engine();

    llama_model_params model_params = llama_model_default_params();
    // Lista de motores para el modelo de texto, acabada en nullptr. Vacía = solo CPU.
    ggml_backend_dev_t devices[] = {text_device, nullptr};
    model_params.devices = devices;
    model_params.n_gpu_layers = text_device != nullptr ? 999 : 0;
    engine->model = llama_model_load_from_file(to_string(env, model_path).c_str(), model_params);
    if (engine->model == nullptr) {
        free_engine(engine);
        throw_java(env, "no se pudo cargar el modelo");
        return 0;
    }

    llama_context_params ctx_params = llama_context_default_params();
    ctx_params.n_ctx = n_ctx;
    ctx_params.n_batch = n_ctx; // la imagen entera cabe en un lote
    ctx_params.n_threads = n_threads;
    ctx_params.n_threads_batch = n_threads;
    engine->n_batch = n_ctx;
    engine->lctx = llama_init_from_model(engine->model, ctx_params);
    if (engine->lctx == nullptr) {
        free_engine(engine);
        throw_java(env, "no se pudo crear el contexto");
        return 0;
    }

    // En modo GPU el modelo de texto no toca OpenCL, así que nadie lo ha arrancado todavía.
    // El proyector da por hecho que sí y se cae si no: se arranca aquí y se deja abierto.
    if (accelerator == 1) {
        engine->gpu = ggml_backend_dev_init(vision_device, nullptr);
        if (engine->gpu == nullptr) {
            free_engine(engine);
            throw_java(env, "no se pudo arrancar la GPU");
            return 0;
        }
    }

    mtmd_context_params mtmd_params = mtmd_context_params_default();
    mtmd_params.use_gpu = vision_device != nullptr;
    mtmd_params.device = vision_device;
    mtmd_params.n_threads = n_threads;
    mtmd_params.print_timings = false;
    // El mismo rango de tamaño de imagen que en la evaluación en PC.
    mtmd_params.image_min_tokens = 64;
    mtmd_params.image_max_tokens = 16384;
    engine->mctx = mtmd_init_from_file(to_string(env, mmproj_path).c_str(), engine->model, mtmd_params);
    if (engine->mctx == nullptr) {
        free_engine(engine);
        throw_java(env, "no se pudo cargar el proyector de imagen");
        return 0;
    }

    LOGI("modelo cargado: %d hilos, contexto %d, acelerador %d", n_threads, n_ctx, (int) accelerator);
    return reinterpret_cast<jlong>(engine);
}

// Lee un ticket. `image` es el fichero de imagen (JPEG o PNG) en bytes y `prompt`
// la conversación ya montada, con el marcador de imagen de mtmd dentro.
// Devuelve el texto generado en UTF-8.
JNIEXPORT jbyteArray JNICALL Java_com_proyectoaap_tickets_llm_LlamaBridge_nativeExtract(
        JNIEnv * env, jobject, jlong handle, jbyteArray image, jstring prompt, jstring grammar,
        jint max_tokens, jobject progress) {
    auto * engine = reinterpret_cast<Engine *>(handle);
    if (engine == nullptr) {
        throw_java(env, "el modelo no está cargado");
        return nullptr;
    }
    g_cancel = false;
    const double t_start = now_ms();

    // Cada ticket empieza de cero: se borra lo que el modelo recordaba del anterior.
    llama_memory_clear(llama_get_memory(engine->lctx), true);

    // 1. Imagen: de bytes de fichero a mapa de píxeles.
    const jsize image_len = env->GetArrayLength(image);
    jbyte * image_bytes = env->GetByteArrayElements(image, nullptr);
    mtmd_helper_bitmap_wrapper wrapper = mtmd_helper_bitmap_init_from_buf(
            engine->mctx, reinterpret_cast<const unsigned char *>(image_bytes), image_len, false,
            mtmd_helper_init_opt_default());
    env->ReleaseByteArrayElements(image, image_bytes, JNI_ABORT);
    if (wrapper.bitmap == nullptr) {
        throw_java(env, "no se pudo leer la imagen");
        return nullptr;
    }

    // 2. Texto e imagen a trozos: el marcador del texto se sustituye por la imagen.
    const std::string prompt_text = to_string(env, prompt);
    mtmd_input_text text;
    text.text = prompt_text.c_str();
    text.text_len = prompt_text.size();
    text.add_special = true;
    text.parse_special = true; // <|im_start|> y compañía son tokens, no texto
    mtmd_input_chunks * chunks = mtmd_input_chunks_init();
    const mtmd_bitmap * bitmaps[] = {wrapper.bitmap};
    int32_t status = mtmd_tokenize(engine->mctx, chunks, &text, bitmaps, 1);
    if (status != 0) {
        mtmd_input_chunks_free(chunks);
        mtmd_bitmap_free(wrapper.bitmap);
        throw_java(env, "no se pudo preparar la entrada: " + std::to_string(status));
        return nullptr;
    }
    const size_t n_prompt = mtmd_helper_get_n_tokens(chunks);

    // 3. El modelo procesa la entrada: codifica la imagen con el proyector y lee todo.
    llama_pos n_past = 0;
    status = mtmd_helper_eval_chunks(engine->mctx, engine->lctx, chunks, 0, 0, engine->n_batch, true, &n_past);
    mtmd_input_chunks_free(chunks);
    mtmd_bitmap_free(wrapper.bitmap);
    if (status != 0) {
        throw_java(env, "fallo al procesar la entrada: " + std::to_string(status));
        return nullptr;
    }
    const double t_prompt = now_ms();

    // 4. Muestreo voraz (siempre el token más probable), restringido por la gramática.
    const llama_vocab * vocab = llama_model_get_vocab(engine->model);
    const std::string grammar_text = to_string(env, grammar);
    llama_sampler * rules = nullptr;
    if (!grammar_text.empty()) {
        rules = llama_sampler_init_grammar(vocab, grammar_text.c_str(), "root");
        if (rules == nullptr) {
            throw_java(env, "gramática no válida");
            return nullptr;
        }
    }

    jmethodID on_token = nullptr;
    if (progress != nullptr) {
        on_token = env->GetMethodID(env->GetObjectClass(progress), "onToken", "(I)V");
    }

    // 5. Generación token a token, hasta el token de fin o el tope.
    llama_batch_ext * batch = llama_batch_ext_init(engine->lctx);
    std::string output;
    int n_generated = 0;
    bool failed = false;
    // El muestreador lanza una excepción de C++ si el modelo da valores sin sentido y ningún
    // token encaja en la gramática. Una excepción que cruza a Java mata la app: se captura aquí.
    try {
        while (n_generated < max_tokens && !g_cancel) {
            const llama_token token = pick_token(engine->lctx, vocab, rules);
            if (llama_vocab_is_eog(vocab, token)) break;
            output += token_text(vocab, token);
            n_generated++;
            if (on_token != nullptr) env->CallVoidMethod(progress, on_token, n_generated);

            // El token elegido entra en el modelo para calcular el siguiente.
            llama_batch_ext_clear(batch);
            const int32_t index = llama_batch_ext_add_token(batch, 0, token);
            const llama_pos position = n_past++;
            if (index < 0 || !llama_batch_ext_set_pos(batch, index, &position) ||
                !llama_batch_ext_set_output_logits(batch, index, true) ||
                llama_process(engine->lctx, LLAMA_PROCESS_TYPE_DECODE, batch) != 0) {
                failed = true;
                break;
            }
        }
    } catch (const std::exception & error) {
        LOGE("excepción al generar: %s", error.what());
        failed = true;
    }
    llama_batch_ext_free(batch);
    if (rules != nullptr) llama_sampler_free(rules);
    if (failed) {
        throw_java(env, "fallo al generar");
        return nullptr;
    }

    const double t_end = now_ms();
    engine->timings[0] = t_prompt - t_start;
    engine->timings[1] = t_end - t_prompt;
    engine->timings[2] = static_cast<double>(n_prompt);
    engine->timings[3] = static_cast<double>(n_generated);
    LOGI("entrada %zu tokens en %.0f ms; salida %d tokens en %.0f ms", n_prompt,
         engine->timings[0], n_generated, engine->timings[1]);

    jbyteArray result = env->NewByteArray(static_cast<jsize>(output.size()));
    env->SetByteArrayRegion(result, 0, static_cast<jsize>(output.size()),
                            reinterpret_cast<const jbyte *>(output.data()));
    return result;
}

JNIEXPORT jdoubleArray JNICALL Java_com_proyectoaap_tickets_llm_LlamaBridge_nativeTimings(
        JNIEnv * env, jobject, jlong handle) {
    auto * engine = reinterpret_cast<Engine *>(handle);
    jdoubleArray result = env->NewDoubleArray(4);
    if (engine != nullptr) env->SetDoubleArrayRegion(result, 0, 4, engine->timings);
    return result;
}

JNIEXPORT void JNICALL Java_com_proyectoaap_tickets_llm_LlamaBridge_nativeCancel(JNIEnv *, jobject) {
    g_cancel = true;
}

JNIEXPORT void JNICALL Java_com_proyectoaap_tickets_llm_LlamaBridge_nativeFree(
        JNIEnv *, jobject, jlong handle) {
    free_engine(reinterpret_cast<Engine *>(handle));
}

} // extern "C"
