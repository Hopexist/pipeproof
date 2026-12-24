// Replaces the riscv-tests environment, which needs CSRs that this core lacks.
// A program ends with ECALL. a0 is 42 if it passed; if not, gp holds the failing test number.
#ifndef PIPEPROOF_RISCV_TEST_H
#define PIPEPROOF_RISCV_TEST_H

#define RVTEST_RV64U
#define RVTEST_RV32U
#define TESTNUM gp

#define RVTEST_CODE_BEGIN .text; .globl _start; _start:
#define RVTEST_CODE_END
#define RVTEST_PASS li a0, 42; ecall
#define RVTEST_FAIL li a0, 1; ecall

#define RVTEST_DATA_BEGIN
#define RVTEST_DATA_END

#endif
