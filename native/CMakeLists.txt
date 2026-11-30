cmake_minimum_required(VERSION 3.20)
project(mes_native_core VERSION 0.1.0 LANGUAGES CXX)

# Host-neutral DSP only. This target is not a VST plug-in or an installer.
add_library(mes_native_core STATIC src/marimba.cpp)
target_include_directories(mes_native_core PUBLIC include)
target_compile_features(mes_native_core PUBLIC cxx_std_17)
if(MSVC)
    target_compile_options(mes_native_core PRIVATE /W4 /permissive- /fp:strict)
else()
    target_compile_options(mes_native_core PRIVATE -Wall -Wextra -Wpedantic -ffp-contract=off)
endif()

include(CTest)
if(BUILD_TESTING)
    add_executable(mes_native_tests tests/test_marimba.cpp)
    target_link_libraries(mes_native_tests PRIVATE mes_native_core)
    add_test(NAME mes_native_core COMMAND mes_native_tests)
endif()
