/* Minimal test macros: count failures, print file/line/expression, and make main return non-zero. */
#ifndef CHECK_H
#define CHECK_H

#include <stdio.h>

static int check_failure_count = 0;
static int check_count = 0;

#define CHECK(condition) \
    do { \
        check_count++; \
        if (!(condition)) { \
            printf("%s:%d: CHECK failed: %s\n", __FILE__, __LINE__, #condition); \
            check_failure_count++; \
        } \
    } while (0)

#define CHECK_EQ(actual, expected) \
    do { \
        long long check_actual_ = (long long)(actual); \
        long long check_expected_ = (long long)(expected); \
        check_count++; \
        if (check_actual_ != check_expected_) { \
            printf("%s:%d: CHECK_EQ failed: %s == %s (actual %lld, expected %lld)\n", \
                   __FILE__, __LINE__, #actual, #expected, check_actual_, check_expected_); \
            check_failure_count++; \
        } \
    } while (0)

/* Use as the last statement of main: prints a summary and returns the exit code. */
#define CHECK_FINISH() \
    do { \
        printf("%d checks, %d failures\n", check_count, check_failure_count); \
        return check_failure_count == 0 ? 0 : 1; \
    } while (0)

#endif /* CHECK_H */
