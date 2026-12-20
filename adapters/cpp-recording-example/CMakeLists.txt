cmake_minimum_required(VERSION 3.20)
project(operator_recording_example LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)
add_library(recording_analysis STATIC recording.cpp statistics.cpp)

add_executable(recording_stats main.cpp)
target_link_libraries(recording_stats PRIVATE recording_analysis)

include(CTest)
if(BUILD_TESTING)
    add_executable(recording_tests recording_tests.cpp)
    target_link_libraries(recording_tests PRIVATE recording_analysis)
    add_test(NAME recording_unit_tests COMMAND recording_tests)
    add_test(NAME recorded_lesson
        COMMAND ${CMAKE_COMMAND} "-DPROGRAM=$<TARGET_FILE:recording_stats>"
        "-DINPUT=${CMAKE_CURRENT_SOURCE_DIR}/fixtures/lesson-uav.csv"
        "-DEXPECTED=${CMAKE_CURRENT_SOURCE_DIR}/fixtures/lesson-uav.expected.txt"
        -P "${CMAKE_CURRENT_SOURCE_DIR}/check_cli.cmake")
    add_test(NAME empty_recording
        COMMAND ${CMAKE_COMMAND} "-DPROGRAM=$<TARGET_FILE:recording_stats>"
        "-DINPUT=${CMAKE_CURRENT_SOURCE_DIR}/fixtures/empty.csv"
        "-DDIAGNOSTIC=line 2: recording has no samples"
        -P "${CMAKE_CURRENT_SOURCE_DIR}/check_cli.cmake")
    add_test(NAME invalid_speed
        COMMAND ${CMAKE_COMMAND} "-DPROGRAM=$<TARGET_FILE:recording_stats>"
        "-DINPUT=${CMAKE_CURRENT_SOURCE_DIR}/fixtures/invalid.csv"
        "-DDIAGNOSTIC=line 3: invalid speed_mps"
        -P "${CMAKE_CURRENT_SOURCE_DIR}/check_cli.cmake")
endif()
