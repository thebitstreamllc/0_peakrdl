

import csr_pkg::*;

module csr_wrap
(
    input wire           clk,
    input wire           rst,

    input  wire          i_button,
    output wire [3:0]    o_led,

    output logic         s_axil_awready,
    input  wire          s_axil_awvalid,
    input  wire [4:0]    s_axil_awaddr,
    input  wire [2:0]    s_axil_awprot,
    output logic         s_axil_wready,
    input  wire          s_axil_wvalid,
    input  wire [31:0]   s_axil_wdata,
    input  wire [3:0]    s_axil_wstrb,
    input  wire          s_axil_bready,
    output logic         s_axil_bvalid,
    output logic [1:0]   s_axil_bresp,
    output logic         s_axil_arready,
    input  wire          s_axil_arvalid,
    input  wire [4:0]    s_axil_araddr,
    input  wire [2:0]    s_axil_arprot,
    input  wire          s_axil_rready,
    output logic         s_axil_rvalid,
    output logic [31:0]  s_axil_rdata,
    output logic [1:0]   s_axil_rresp


);


    csr_pkg::csr__in_t      hwif_in;
    csr_pkg::csr__out_t     hwif_out;




    (* ASYNC_REG = "TRUE" *) logic [2:0] button_q;
    logic [31:0] count;
    always_ff @(posedge clk) begin
        if (rst) begin
            button_q <= '0;
            count <= '0;
        end else begin
            button_q <= {button_q[1:0], i_button};
            if (button_q[2:1] == 2'b01) begin
                count <= count + 1;
            end
        end
    end 

    
    assign o_led[3:0] = hwif_out.CONTROL.LED.value[3:0];
    assign hwif_in.STATUS.COUNT.next = count;
    

    



    csr csr_inst (
        .clk                (  clk             ),
        .rst                (  rst             ),
        .hwif_in            (  hwif_in         ),
        .hwif_out           (  hwif_out        ),
        .s_axil_awready     (  s_axil_awready  ),
        .s_axil_awvalid     (  s_axil_awvalid  ),
        .s_axil_awaddr      (  s_axil_awaddr   ),
        .s_axil_awprot      (  s_axil_awprot   ),
        .s_axil_wready      (  s_axil_wready   ),
        .s_axil_wvalid      (  s_axil_wvalid   ),
        .s_axil_wdata       (  s_axil_wdata    ),
        .s_axil_wstrb       (  s_axil_wstrb    ),
        .s_axil_bready      (  s_axil_bready   ),
        .s_axil_bvalid      (  s_axil_bvalid   ),
        .s_axil_bresp       (  s_axil_bresp    ),
        .s_axil_arready     (  s_axil_arready  ),
        .s_axil_arvalid     (  s_axil_arvalid  ),
        .s_axil_araddr      (  s_axil_araddr   ),
        .s_axil_arprot      (  s_axil_arprot   ),
        .s_axil_rready      (  s_axil_rready   ),
        .s_axil_rvalid      (  s_axil_rvalid   ),
        .s_axil_rdata       (  s_axil_rdata    ),
        .s_axil_rresp       (  s_axil_rresp    )

    );


endmodule 