# expect: a0=1 cause=illegal
# SLLI with instruction bit 25 set is a 6-bit shift. That is legal in RV64I only.
    li   a0, 1
    .word 0x02051513
    li   a0, 2
