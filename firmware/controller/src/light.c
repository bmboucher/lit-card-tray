#include "light.h"

#include "config.h"

void light_init(struct light *light)
{
    light->dark = false;
    light->sampled = false;
    light->hold_start_ms = 0u;
}

void light_restart_hold(struct light *light, uint32_t now_ms)
{
    light->sampled = false;
    light->hold_start_ms = now_ms;
}

void light_add_sample(struct light *light, uint16_t reading, uint32_t now_ms)
{
    if (reading >= CONFIG_LIGHT_DARK_READING) {
        light->dark = true;
    } else if (reading <= CONFIG_LIGHT_LIGHT_READING) {
        light->dark = false;
    }
    if (!light->dark) {
        light->hold_start_ms = now_ms;
    }
    light->sampled = true;
}

bool light_dark_held(const struct light *light, uint32_t now_ms)
{
    return light->dark && light->sampled && now_ms - light->hold_start_ms >= CONFIG_DARK_HOLD_MS;
}
