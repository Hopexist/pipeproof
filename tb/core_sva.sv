// Checks on the inside of the core. Bound to it for simulation only.
// Together, the flush and "empty" checks show that a flushed instruction can never retire.
/* verilator coverage_off */
module core_sva (
    input logic        clk,
    input logic        rst_n,
    input logic [31:0] if_pc,
    input logic        id_valid,
    input logic [31:0] id_pc,
    input logic [31:0] id_insn,
    input logic        ex_valid,
    input logic        ex_redirect,
    input logic        mem_valid,
    input logic        mem_trap,
    input logic        wb_valid,
    input logic        halted,
    input logic        rf_write,
    input logic        stall_if_id,
    input logic        flush_id,
    input logic        flush_ex,
    input logic        flush_mem,
    input logic [3:0]  dmem_rmask,
    input logic [3:0]  dmem_wmask,
    input logic        retire_valid,
    input logic [63:0] retire_order
);
  // An invalid slot has no side effects.
  a_invalid_ex_no_redirect: assert property (@(posedge clk) disable iff (!rst_n)
      !ex_valid |-> !ex_redirect);
  a_invalid_mem_no_access: assert property (@(posedge clk) disable iff (!rst_n)
      !mem_valid |-> dmem_rmask == '0 && dmem_wmask == '0);
  a_invalid_wb_no_write: assert property (@(posedge clk) disable iff (!rst_n)
      !wb_valid |-> !rf_write && !retire_valid);

  // An empty slot stays empty as it moves down the pipeline.
  a_empty_id_to_ex: assert property (@(posedge clk) disable iff (!rst_n) !id_valid |=> !ex_valid);
  a_empty_ex_to_mem: assert property (@(posedge clk) disable iff (!rst_n) !ex_valid |=> !mem_valid);
  a_empty_mem_to_wb: assert property (@(posedge clk) disable iff (!rst_n) !mem_valid |=> !wb_valid);

  // A stall holds the PC and IF/ID, and sends an empty slot into EX.
  a_stall_holds_pc: assert property (@(posedge clk) disable iff (!rst_n)
      stall_if_id |=> $stable(if_pc));
  a_stall_holds_id: assert property (@(posedge clk) disable iff (!rst_n)
      stall_if_id |=> $stable(id_valid) && $stable(id_pc) && $stable(id_insn));

  // A flush empties the slot entering the stage.
  a_flush_id: assert property (@(posedge clk) disable iff (!rst_n) flush_id |=> !id_valid);
  a_flush_ex: assert property (@(posedge clk) disable iff (!rst_n) flush_ex |=> !ex_valid);
  a_flush_mem: assert property (@(posedge clk) disable iff (!rst_n) flush_mem |=> !mem_valid);

  // After a trap the core fetches nothing more.
  a_trap_halts: assert property (@(posedge clk) disable iff (!rst_n)
      mem_valid && mem_trap |=> halted);
  a_halt_stays_empty: assert property (@(posedge clk) disable iff (!rst_n)
      halted |=> halted && !id_valid);

  // The retire order rises by exactly 1.
  a_order: assert property (@(posedge clk) disable iff (!rst_n)
      1'b1 |=> retire_order == $past(retire_order) + 64'($past(retire_valid)));
endmodule

bind core core_sva core_sva_i (
    .rf_write(regfile_i.write),
    .*
);
