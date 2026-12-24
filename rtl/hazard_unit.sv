module hazard_unit
  import rv32_pkg::*;
(
    input  logic       id_valid,
    input  logic [4:0] id_rs1,
    input  logic [4:0] id_rs2,
    input  logic       ex_valid,
    input  logic [4:0] ex_rs1,
    input  logic [4:0] ex_rs2,
    input  logic [4:0] ex_rd,
    input  logic       ex_is_load,
    input  logic       ex_redirect,
    input  logic       mem_valid,
    input  logic [4:0] mem_rd,
    input  logic       mem_trap,
    input  logic       wb_valid,
    input  logic [4:0] wb_rd,
    output fwd_sel_e   ex_fwd_rs1,
    output fwd_sel_e   ex_fwd_rs2,
    output logic       stall_if_id,  // hold the PC and IF/ID
    output logic       flush_id,     // these three empty the slot entering the stage
    output logic       flush_ex,
    output logic       flush_mem
);
  logic load_use, redirect, trap;

  assign redirect = ex_valid && ex_redirect;
  assign trap     = mem_valid && mem_trap;
  assign load_use = id_valid && ex_valid && ex_is_load && ex_rd != '0
                    && (ex_rd == id_rs1 || ex_rd == id_rs2);

  // The younger result in MEM wins over WB. x0 is never forwarded.
  always_comb begin
    if (mem_valid && mem_rd != '0 && mem_rd == ex_rs1)    ex_fwd_rs1 = FWD_MEM;
    else if (wb_valid && wb_rd != '0 && wb_rd == ex_rs1)  ex_fwd_rs1 = FWD_WB;
    else                                                  ex_fwd_rs1 = FWD_NONE;

    if (mem_valid && mem_rd != '0 && mem_rd == ex_rs2)    ex_fwd_rs2 = FWD_MEM;
    else if (wb_valid && wb_rd != '0 && wb_rd == ex_rs2)  ex_fwd_rs2 = FWD_WB;
    else                                                  ex_fwd_rs2 = FWD_NONE;
  end

  // A flush wins over a stall: the stalled instruction is being discarded.
  assign stall_if_id = load_use && !redirect && !trap;
  assign flush_id    = redirect || trap;
  assign flush_ex    = redirect || trap || load_use;
  assign flush_mem   = trap;
endmodule
