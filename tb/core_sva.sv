// Checks on the inside of the core. Bound to it for simulation only.
/* verilator coverage_off */
module core_sva (
    input logic        clk,
    input logic        rst_n,
    input logic        id_valid,
    input logic        ex_valid,
    input logic        mem_valid,
    input logic        wb_valid,
    input logic        rf_write,
    input logic [3:0]  dmem_rmask,
    input logic [3:0]  dmem_wmask,
    input logic        retire_valid,
    input logic [63:0] retire_order
);
  // An invalid slot has no side effects.
  a_invalid_mem_no_access: assert property (@(posedge clk) disable iff (!rst_n)
      !mem_valid |-> dmem_rmask == '0 && dmem_wmask == '0);
  a_invalid_wb_no_write: assert property (@(posedge clk) disable iff (!rst_n)
      !wb_valid |-> !rf_write && !retire_valid);

  // An empty slot stays empty as it moves down the pipeline.
  a_empty_id_to_ex: assert property (@(posedge clk) disable iff (!rst_n) !id_valid |=> !ex_valid);
  a_empty_ex_to_mem: assert property (@(posedge clk) disable iff (!rst_n) !ex_valid |=> !mem_valid);
  a_empty_mem_to_wb: assert property (@(posedge clk) disable iff (!rst_n) !mem_valid |=> !wb_valid);

  // The retire order rises by exactly 1.
  a_order: assert property (@(posedge clk) disable iff (!rst_n)
      1'b1 |=> retire_order == $past(retire_order) + 64'($past(retire_valid)));
endmodule

bind core core_sva core_sva_i (
    .rf_write(regfile_i.write),
    .*
);
