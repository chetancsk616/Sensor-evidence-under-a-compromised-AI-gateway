/* Minimal test macros. Each test binary covers one module and prints one summary line. */
#pragma once
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static long check_total, check_failed, check_cases;

#define CHECK(cond)                                                                      \
    do {                                                                                 \
        check_total++;                                                                   \
        if (!(cond)) {                                                                   \
            check_failed++;                                                              \
            if (check_failed <= 20) {                                                    \
                printf("  FAIL %s:%d: %s\n", __FILE__, __LINE__, #cond);                 \
            }                                                                            \
        }                                                                                \
    } while (0)

#define CHECK_EQ(a, b)                                                                   \
    do {                                                                                 \
        check_total++;                                                                   \
        const long long a_ = (long long)(a), b_ = (long long)(b);                        \
        if (a_ != b_) {                                                                  \
            check_failed++;                                                              \
            if (check_failed <= 20) {                                                    \
                printf("  FAIL %s:%d: %s = %lld, %s = %lld\n", __FILE__, __LINE__, #a, a_, #b, b_); \
            }                                                                            \
        }                                                                                \
    } while (0)

#define CHECK_STR(a, b) CHECK(strcmp((a), (b)) == 0)

#define RUN(fn)        \
    do {               \
        check_cases++; \
        fn();          \
    } while (0)

static inline int check_report(const char *module)
{
    printf("RESULT,%s,%ld,%ld,%ld\n", module, check_cases, check_total, check_failed);
    return check_failed == 0 ? 0 : 1;
}
