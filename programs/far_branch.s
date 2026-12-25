# The shortest forward branch that needs bit 11 of the offset. It leaves the program, where a fetch reads 0.
# expect: a0=1 cause=illegal
    li   a0, 1
    .word 0x000000e3        # beq zero, zero, .+2048
    li   a0, 2
