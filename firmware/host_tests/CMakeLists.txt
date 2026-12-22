cmake_minimum_required(VERSION 3.16)
project(driver_board_host_tests C)

set(CMAKE_C_STANDARD 11)
set(CMAKE_C_STANDARD_REQUIRED ON)

if(MSVC)
    add_compile_options(/W4)
endif()

enable_testing()

set(SOURCE_DIR ${CMAKE_CURRENT_SOURCE_DIR}/../src)

# Each test is one executable built from the portable sources it needs.
function(add_host_test name)
    set(sources ${CMAKE_CURRENT_SOURCE_DIR}/${name}.c)
    foreach(source ${ARGN})
        list(APPEND sources ${SOURCE_DIR}/${source})
    endforeach()
    add_executable(${name} ${sources})
    target_include_directories(${name} PRIVATE ${SOURCE_DIR} ${CMAKE_CURRENT_SOURCE_DIR})
    add_test(NAME ${name} COMMAND ${name})
endfunction()

add_host_test(test_charlieplex charlieplex.c)
add_host_test(test_slice)
add_host_test(test_regmap regmap.c)
add_host_test(test_scan_core scan_core.c charlieplex.c)
