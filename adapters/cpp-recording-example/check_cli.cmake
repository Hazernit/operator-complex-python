execute_process(
    COMMAND "${PROGRAM}" "${INPUT}"
    RESULT_VARIABLE result OUTPUT_VARIABLE output ERROR_VARIABLE error
)

if(DEFINED EXPECTED)
    file(READ "${EXPECTED}" expected)
    string(REPLACE "\r\n" "\n" expected "${expected}")
    string(REPLACE "\r\n" "\n" output "${output}")
    if(NOT result STREQUAL "0" OR NOT output STREQUAL expected OR NOT error STREQUAL "")
        message(FATAL_ERROR "Unexpected CLI result ${result}\nstdout:\n${output}\nstderr:\n${error}")
    endif()
else()
    string(FIND "${error}" "${DIAGNOSTIC}" diagnostic_position)
    if(NOT result STREQUAL "1" OR NOT output STREQUAL "" OR diagnostic_position LESS 0)
        message(FATAL_ERROR "Expected input error with no statistics\nresult: ${result}\nstdout:\n${output}\nstderr:\n${error}")
    endif()
endif()
