import cocotb

from model.isa import CORNERS, MASK32, signed
from lib.stimulus import check, compare, seeded_rng, settle

# funct3: (name, bytes, sign-extends)
LOADS = {0: ("lb", 1, True), 1: ("lh", 2, True), 2: ("lw", 4, False), 4: ("lbu", 1, False), 5: ("lhu", 2, False)}
STORES = {0: ("sb", 1), 1: ("sh", 2), 2: ("sw", 4)}


async def drive(dut, kind, op, addr, store_data=0, mem_rdata=0):
    await settle(
        dut, is_load=kind == "load", is_store=kind == "store", op=op,
        addr=addr, store_data=store_data, mem_rdata=mem_rdata,
    )  # fmt: skip


def words(rng):
    return CORNERS + [0x80FF_7F01, 0x7F80_01FF] + [rng.getrandbits(32) for _ in range(100)]


@cocotb.test()
async def loads(dut):
    rng = seeded_rng()
    for op, (name, size, extend) in LOADS.items():
        for offset in range(4):
            for rdata in words(rng):
                addr = rng.getrandbits(30) << 2 | offset
                await drive(dut, "load", op, addr, rng.getrandbits(32), rdata)
                context = f"{name} addr={addr:#x} rdata={rdata:#x}"
                if offset % size:
                    check(dut, context, misaligned=1, mem_rmask=0, mem_wmask=0)
                    continue
                value = int.from_bytes(rdata.to_bytes(4, "little")[offset : offset + size], "little")
                if extend:
                    value = signed(value, 8 * size) & MASK32
                mask = ((1 << size) - 1) << offset
                check(
                    dut, context, misaligned=0, mem_addr=addr - offset,
                    mem_rmask=mask, mem_wmask=0, load_data=value,
                )  # fmt: skip


@cocotb.test()
async def stores(dut):
    rng = seeded_rng()
    for op, (name, size) in STORES.items():
        for offset in range(4):
            for data in words(rng):
                addr = rng.getrandbits(30) << 2 | offset
                await drive(dut, "store", op, addr, data, rng.getrandbits(32))
                context = f"{name} addr={addr:#x} data={data:#x}"
                if offset % size:
                    check(dut, context, misaligned=1, mem_rmask=0, mem_wmask=0)
                    continue
                mask = ((1 << size) - 1) << offset
                check(dut, context, misaligned=0, mem_addr=addr - offset, mem_rmask=0, mem_wmask=mask)
                # Lanes outside the write mask carry no meaning, so compare only the stored bytes.
                low = (1 << 8 * size) - 1
                stored = dut.mem_wdata.value.to_unsigned() >> 8 * offset & low
                compare(context, {"stored": stored}, {"stored": data & low})


@cocotb.test()
async def other_instructions_never_touch_memory(dut):
    for op in range(8):
        for offset in range(4):
            await drive(dut, None, op, offset, MASK32, MASK32)
            check(dut, f"op={op} offset={offset}", mem_rmask=0, mem_wmask=0, misaligned=0)
    for op in (3, 6, 7):  # not load encodings; the decoder rejects them
        await drive(dut, "load", op, 0, 0, MASK32)
        check(dut, f"op={op}", mem_rmask=0, mem_wmask=0, load_data=0)
