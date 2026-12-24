# A load followed at once by a store that uses the loaded value, as data and as address.
# expect: a0=0x1234 a1=0x1234 a2=0x34 a3=9 0x10004=0x1234 0x10008=0x34 0x10010=9
    li   s0, 0x10000
    li   t0, 0x1234
    sw   t0, 0(s0)
    lw   t1, 0(s0)
    sw   t1, 4(s0)          # store data
    lb   t2, 0(s0)
    sb   t2, 8(s0)
    li   t3, 0x10010
    sw   t3, 12(s0)
    li   t5, 9
    lw   t4, 12(s0)
    sw   t5, 0(t4)          # store address
    lw   a0, 0(s0)
    lw   a1, 4(s0)
    lw   a2, 8(s0)
    lw   a3, 16(s0)
    ecall
