cmake_minimum_required(VERSION 3.16)
project(controller_host_tests C)

set(CMAKE_C_STANDARD 11)
set(CMAKE_C_STANDARD_REQUIRED ON)

if(MSVC)
    add_compile_options(/W4 /WX)
endif()

enable_testing()

set(SOURCE_DIR ${CMAKE_CURRENT_SOURCE_DIR}/../src)

# Each test is one executable built from the portable sources it needs.
function(add_host_test name)
    set(sources ${CMAKE_CURRENT_SOURCE_DIR}/${name}.c)
    foreach(source ${ARGN})
        if(source STREQUAL "fake_hal.c")
            list(APPEND sources ${CMAKE_CURRENT_SOURCE_DIR}/${source})
        else()
            list(APPEND sources ${SOURCE_DIR}/${source})
        endif()
    endforeach()
    add_executable(${name} ${sources})
    target_include_directories(${name} PRIVATE ${SOURCE_DIR} ${CMAKE_CURRENT_SOURCE_DIR})
    add_test(NAME ${name} COMMAND ${name})
endfunction()

add_host_test(test_slots rng.c draw.c animation.c)
add_host_test(test_inputs button.c light.c)
add_host_test(test_state state.c)
add_host_test(test_power power.c fake_hal.c)
add_host_test(test_battery battery.c)
add_host_test(test_controller controller.c state.c power.c button.c light.c battery.c rng.c draw.c animation.c fake_hal.c)
add_host_test(test_slot_setting controller.c state.c power.c button.c light.c battery.c rng.c draw.c animation.c fake_hal.c)
target_compile_definitions(test_slot_setting PRIVATE CONFIG_SLOTS_IN_USE=7)
