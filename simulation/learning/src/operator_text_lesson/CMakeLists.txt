cmake_minimum_required(VERSION 3.16)
project(operator_text_lesson NONE)

find_package(ament_cmake REQUIRED)

if(BUILD_TESTING)
  find_package(ament_cmake_pytest REQUIRED)
  ament_has_pytest(has_pytest PYTHON_EXECUTABLE Python3::Interpreter)
  if(NOT has_pytest)
    message(FATAL_ERROR "Install python3-pytest or select the system Python 3 interpreter")
  endif()
  ament_add_pytest_test(text_exchange text_exchange.py NOCAPTURE TIMEOUT 20)
endif()

ament_package()
