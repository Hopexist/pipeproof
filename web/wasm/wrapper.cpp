// Runs the Verilator model of the core for the website, with both memories in C++.
// One step is one clock cycle, counted as in tb/lib/core_driver.py: cycle 1 fetches the first instruction.
#include <cstdint>
#include <memory>
#include <unordered_map>
#include <vector>

#include "Vcore.h"
#include "Vcore___024root.h"

#define FIELDS(F) \
  F(retire_valid, top->retire_valid) \
  F(order, top->retire_order) \
  F(insn, top->retire_insn) \
  F(pc, top->retire_pc) \
  F(next_pc, top->retire_next_pc) \
  F(rd_addr, top->retire_rd_addr) \
  F(rd_wdata, top->retire_rd_wdata) \
  F(mem_addr, top->retire_mem_addr) \
  F(mem_rmask, top->retire_mem_rmask) \
  F(mem_wmask, top->retire_mem_wmask) \
  F(mem_rdata, top->retire_mem_rdata) \
  F(mem_wdata, top->retire_mem_wdata) \
  F(trap, top->retire_trap) \
  F(if_pc, top->rootp->core__DOT__if_pc) \
  F(halted, top->rootp->core__DOT__halted) \
  F(stall_if_id, top->rootp->core__DOT__stall_if_id) \
  F(flush_id, top->rootp->core__DOT__flush_id) \
  F(flush_ex, top->rootp->core__DOT__flush_ex) \
  F(flush_mem, top->rootp->core__DOT__flush_mem) \
  F(id_valid, top->rootp->core__DOT__id_valid) \
  F(id_pc, top->rootp->core__DOT__id_pc) \
  F(ex_valid, top->rootp->core__DOT__ex_valid) \
  F(ex_pc, top->rootp->core__DOT__ex_pc) \
  F(ex_redirect, top->rootp->core__DOT__ex_redirect) \
  F(ex_fwd_rs1, top->rootp->core__DOT__ex_fwd_rs1) \
  F(ex_fwd_rs2, top->rootp->core__DOT__ex_fwd_rs2) \
  F(mem_valid, top->rootp->core__DOT__mem_valid) \
  F(mem_pc, top->rootp->core__DOT__mem_pc)

#define NAME(name, value) #name ","
#define VALUE(name, value) static_cast<uint32_t>(value),

static std::unique_ptr<VerilatedContext> context;
static std::unique_ptr<Vcore> top;
static std::vector<uint32_t> program;
static std::unordered_map<uint32_t, uint8_t> data;
static std::vector<uint32_t> state;

static void clock_edge() {
  top->clk = 1;
  top->eval();
  top->clk = 0;
  top->eval();
}

extern "C" {

const char* field_names() { return FIELDS(NAME); }

// Returns where to write the program's words.
uint32_t* load_program(uint32_t words) {
  program.assign(words, 0);
  return program.data();
}

void reset() {
  top.reset();
  context = std::make_unique<VerilatedContext>();
  top = std::make_unique<Vcore>(context.get());
  data.clear();
  top->rst_n = 0;
  top->clk = 0;
  top->eval();
  clock_edge();
  clock_edge();
  top->rst_n = 1;
  top->eval();
}

void step() {
  // Both addresses come from registers. A fetch outside the program reads 0, which is illegal.
  const uint32_t index = top->imem_addr / 4;
  top->imem_rdata = index < program.size() ? program[index] : 0;
  uint32_t word = 0;
  for (uint32_t i = 0; i < 4; i++) {
    if (top->dmem_rmask >> i & 1) {
      const auto byte = data.find(top->dmem_addr + i);
      if (byte != data.end()) word |= uint32_t{byte->second} << 8 * i;
    }
    if (top->dmem_wmask >> i & 1) data[top->dmem_addr + i] = top->dmem_wdata >> 8 * i;
  }
  top->dmem_rdata = word;
  top->eval();
  state = {FIELDS(VALUE)};
  clock_edge();
}

// The values of field_names() in the cycle that step() just finished.
const uint32_t* read_state() { return state.data(); }

}
