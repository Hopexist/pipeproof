# expect: a1=1 a2=0 a3=1
# The immediate is sign-extended first and then compared as unsigned, so -1 is the largest number.
    lui  a0, 1
    sltiu a1, a0, -1
    li   a0, -1
    sltiu a2, a0, -1
    li   a0, -2048
    sltiu a3, a0, -2047
    ecall
