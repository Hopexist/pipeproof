# A branch that is not taken must fall through, even if its target is misaligned.
# The assembler refuses such offsets, so the branches are written as words.
# expect: a0=12 t0=1
    li   t0, 1
    li   a0, 0
    .word 0x00500363        # beq x0, t0, .+6
    addi a0, a0, 1
    .word 0xfe500fe3        # beq x0, t0, .-2
    addi a0, a0, 1
    .word 0x00529363        # bne t0, t0, .+6
    addi a0, a0, 1
    .word 0xfe529fe3        # bne t0, t0, .-2
    addi a0, a0, 1
    .word 0x0002c363        # blt t0, x0, .+6
    addi a0, a0, 1
    .word 0xfe02cfe3        # blt t0, x0, .-2
    addi a0, a0, 1
    .word 0x00505363        # bge x0, t0, .+6
    addi a0, a0, 1
    .word 0xfe505fe3        # bge x0, t0, .-2
    addi a0, a0, 1
    .word 0x0002e363        # bltu t0, x0, .+6
    addi a0, a0, 1
    .word 0xfe02efe3        # bltu t0, x0, .-2
    addi a0, a0, 1
    .word 0x00507363        # bgeu x0, t0, .+6
    addi a0, a0, 1
    .word 0xfe507fe3        # bgeu x0, t0, .-2
    addi a0, a0, 1
    ecall
