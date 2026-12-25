# The longest backward jump. It leaves the program, where a fetch reads 0.
# expect: a0=1 ra=8 cause=illegal
    li   a0, 1
    .word 0x800000ef        # jal ra, .-1048576
    li   a0, 2
