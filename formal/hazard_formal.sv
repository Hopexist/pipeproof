// The hazard unit against rules written from the "Expected timing" table in PLAN.md and the
// register semantics of the RISC-V spec, for every input. Nothing is assumed about the inputs.
module hazard_formal
  import rv32_pkg::*;
(
    input logic       clk,
    input logic       id_valid, ex_valid, mem_valid, wb_valid,
    input logic [4:0] id_rs1, id_rs2, ex_rs1, ex_rs2, ex_rd, mem_rd, wb_rd,
    input logic       ex_is_load, ex_redirect, mem_trap
);
  fwd_sel_e ex_fwd_rs1, ex_fwd_rs2;
  logic     stall_if_id, flush_id, flush_ex, flush_mem;
  hazard_unit dut (.*);

  // What the instruction in EX must read: the youngest older result, and never one for x0.
  function automatic fwd_sel_e newest(logic [4:0] rs);
    newest = FWD_NONE;
    if (wb_valid && wb_rd == rs) newest = FWD_WB;
    if (mem_valid && mem_rd == rs) newest = FWD_MEM;
    if (rs == 5'd0) newest = FWD_NONE;
  endfunction

  logic traps, taken, waits;
  always_comb begin
    // A trap in MEM stops everything younger. A taken branch or jump in EX kills the two behind it.
    traps = mem_valid && mem_trap;
    taken = ex_valid && ex_redirect;
    // A load used by the next instruction costs one stall, unless that instruction dies anyway.
    waits = 1'b0;
    if (ex_valid && ex_is_load && id_valid) begin
      if (id_rs1 != 5'd0 && id_rs1 == ex_rd) waits = 1'b1;
      if (id_rs2 != 5'd0 && id_rs2 == ex_rd) waits = 1'b1;
    end
    if (traps || taken) waits = 1'b0;
  end

  always @(posedge clk) begin
    a_forward_rs1: assert (ex_fwd_rs1 == newest(ex_rs1));
    a_forward_rs2: assert (ex_fwd_rs2 == newest(ex_rs2));
    a_stall:       assert (stall_if_id == waits);
    if (traps)      a_trap:  assert (flush_id && flush_ex && flush_mem);
    else if (taken) a_taken: assert (flush_id && flush_ex && !flush_mem);   // 2 flushed slots
    else if (waits) a_wait:  assert (!flush_id && flush_ex && !flush_mem);  // 1 empty slot in EX
    else            a_free:  assert (!flush_id && !flush_ex && !flush_mem); // everything else is free

    c_both_match:  cover (mem_valid && wb_valid && mem_rd == ex_rs1 && wb_rd == ex_rs1 && ex_fwd_rs1 == FWD_MEM);
    c_from_wb:     cover (ex_fwd_rs1 == FWD_WB && ex_fwd_rs2 == FWD_MEM);
    c_x0:          cover (mem_valid && wb_valid && mem_rd == 5'd0 && wb_rd == 5'd0 && ex_rs2 == 5'd0 && ex_fwd_rs2 == FWD_NONE);
    c_stall_rs1:   cover (stall_if_id && ex_rd == id_rs1 && ex_rd != id_rs2);
    c_stall_rs2:   cover (stall_if_id && ex_rd == id_rs2 && ex_rd != id_rs1);
    c_taken:       cover (flush_ex && !flush_mem && taken);
    c_trap:        cover (flush_mem && taken);
    c_nothing:     cover (id_valid && ex_valid && mem_valid && wb_valid && !stall_if_id && !flush_ex);
  end
endmodule
