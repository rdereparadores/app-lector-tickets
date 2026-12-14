# Biblioteca nativa de la app: un puente JNI propio sobre llama.cpp ya compilado.
cmake_minimum_required(VERSION 3.22.1)
project(tickets-jni LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)

# LLAMA_PREBUILT_DIR lo pasa Gradle: el paquete oficial de llama.cpp para Android
# con Snapdragon (carpetas include/ y lib/). Trae tres motores de cálculo:
# CPU, GPU (OpenCL) y NPU (Hexagon). No se compila aquí porque el de la NPU
# necesita el SDK de Qualcomm.
if(NOT EXISTS "${LLAMA_PREBUILT_DIR}/lib/libllama.so")
    message(FATAL_ERROR "No encuentro el paquete de llama.cpp en ${LLAMA_PREBUILT_DIR}")
endif()

# Bibliotecas del paquete contra las que enlaza el puente. Las demás (los motores)
# las arrastran estas al cargarse; Gradle las mete todas en el APK.
foreach(name llama mtmd ggml ggml-base)
    add_library(${name} SHARED IMPORTED)
    set_target_properties(${name} PROPERTIES
        IMPORTED_LOCATION "${LLAMA_PREBUILT_DIR}/lib/lib${name}.so")
endforeach()

add_library(tickets-jni SHARED tickets_jni.cpp)
target_include_directories(tickets-jni PRIVATE "${LLAMA_PREBUILT_DIR}/include")
target_link_libraries(tickets-jni PRIVATE mtmd llama ggml ggml-base android log)
