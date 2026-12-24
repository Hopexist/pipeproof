# Every taken branch or jump is followed by two instructions that would trap. Both must be
# flushed: if one of them traps, the program stops early and a0 is too small.
# expect: a0=6 a1=0 t0=1
    li   t0, 1
    li   a0, 0
    li   a1, 0
    beq  t0, t0, b1
    .word 0xffffffff        # illegal in the first slot, ECALL in the second
    ecall
b1: addi a0, a0, 1
    bne  t0, zero, b2
    ecall                   # and the other way round
    .word 0
b2: addi a0, a0, 1
    j    b3
    ebreak
    .word 0xffffffff
b3: addi a0, a0, 1
    jal  fn
    j    b4
    ecall
fn: addi a0, a0, 1
    ret
    lw   a1, 1(zero)        # misaligned load
    ecall
b4: addi a0, a0, 1
    blt  zero, t0, b5
    sw   t0, 2(zero)        # misaligned store
    jalr a1, 2(zero)        # misaligned jump
b5: addi a0, a0, 1
    ecall
