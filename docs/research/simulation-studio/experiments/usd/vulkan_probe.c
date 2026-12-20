// Device discovery only. No surfaces, GPU workloads, serial numbers or UUIDs.
#include <stdio.h>
#include <stdlib.h>
#include <vulkan/vulkan.h>

static void check(VkResult result, const char *function) {
    if (result != VK_SUCCESS) {
        fprintf(stderr, "%s returned %d\n", function, result);
        exit(EXIT_FAILURE);
    }
}

int main(void) {
    VkApplicationInfo app = {
        .sType = VK_STRUCTURE_TYPE_APPLICATION_INFO,
        .pApplicationName = "Local Vulkan device query",
        .apiVersion = VK_API_VERSION_1_2,
    };
    VkInstanceCreateInfo info = {
        .sType = VK_STRUCTURE_TYPE_INSTANCE_CREATE_INFO,
        .pApplicationInfo = &app,
    };
    VkInstance vk;
    check(vkCreateInstance(&info, NULL, &vk), "vkCreateInstance");
    uint32_t count = 0;
    check(vkEnumeratePhysicalDevices(vk, &count, NULL), "count");
    VkPhysicalDevice *devices = calloc(count, sizeof(*devices));
    if (!devices || !count) {
        vkDestroyInstance(vk, NULL);
        return EXIT_FAILURE;
    }
    check(vkEnumeratePhysicalDevices(vk, &count, devices), "enumerate");
    for (uint32_t i = 0; i < count; ++i) {
        VkPhysicalDeviceProperties props;
        vkGetPhysicalDeviceProperties(devices[i], &props);
        VkPhysicalDeviceRayQueryFeaturesKHR query = {
            .sType = VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_RAY_QUERY_FEATURES_KHR,
        };
        VkPhysicalDeviceAccelerationStructureFeaturesKHR acceleration = {
            .sType = VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_ACCELERATION_STRUCTURE_FEATURES_KHR,
            .pNext = &query,
        };
        VkPhysicalDeviceRayTracingPipelineFeaturesKHR tracing = {
            .sType = VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_RAY_TRACING_PIPELINE_FEATURES_KHR,
            .pNext = &acceleration,
        };
        VkPhysicalDeviceFeatures2 features = {
            .sType = VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_FEATURES_2,
            .pNext = &tracing,
        };
        vkGetPhysicalDeviceFeatures2(devices[i], &features);
        printf("Vulkan device = %s\nAPI = %u.%u.%u\n", props.deviceName,
               VK_API_VERSION_MAJOR(props.apiVersion),
               VK_API_VERSION_MINOR(props.apiVersion),
               VK_API_VERSION_PATCH(props.apiVersion));
        printf("rayTracingPipeline = %u\naccelerationStructure = %u\nrayQuery = %u\n",
               tracing.rayTracingPipeline, acceleration.accelerationStructure,
               query.rayQuery);
    }
    free(devices);
    vkDestroyInstance(vk, NULL);
    return EXIT_SUCCESS;
}
