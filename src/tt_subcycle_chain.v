`timescale 1ps/1ps
`default_nettype none
// The only asynchronous sampling boundary is replica -> snapshot.
// The delay line is feed-forward. No free-running oscillator.
module tt_subcycle_chain(
    input wire clk,rst_n,run,write_cfg,start,permit,tx,oe,loop_in,
    input wire [1:0] control,
    input wire [4:0] fine,
    output wire pad,pad_oe,
    output reg cfg_subcycle_en,cfg_deskew_en,
    output wire busy,
    output reg valid,range_error,
    output reg [7:0] cal_taps_per_clk,deskew_offset_taps,
    output reg [4:0] selected
);
    reg [6:0] phase;
    reg loop_mode,launch;
    reg [111:0] snapshot;
    reg [6:0] count;
    wire [7:0] total={1'b0,count}+{7'd0,snapshot[0]};
    assign busy=phase!=0;
    wire active=cfg_subcycle_en && !run && busy && permit;
    wire returning=loop_mode && active;
    wire cal_source=returning ? loop_in : launch;
    wire [111:0] sc_ref_line;
    wire [31:0] sc_tx_line;
    wire [30:0] sc_mux_line;
    reg staged,send,old_send,staged_oe,send_oe;
    wire [7:0] correction=cfg_deskew_en && valid ? deskew_offset_taps : 8'd0;
    wire [4:0] desired={3'd0,fine}>correction ? fine-correction[4:0] : 5'd0;
    // Select one full clock before launch. Hold throughout a burst and
    // until the last falling edge has drained from every branch.
    always @(posedge clk) begin
        if(!rst_n || !run || !cfg_subcycle_en) begin
            staged<=0; send<=0; old_send<=0; staged_oe<=0; send_oe<=0; selected<=0;
        end else begin
            staged<=tx; send<=staged; old_send<=send;
            staged_oe<=oe; send_oe<=staged_oe;
            if(!staged && !send && !old_send) selected<=desired;
        end
    end
    assign pad=!cfg_subcycle_en ? tx : active ? launch : sc_mux_line[30];
    assign pad_oe=!cfg_subcycle_en ? oe : permit && (active || (run && send_oe));

    // Allow the replica to settle for four cycles before each measurement.
    `ifndef FORMAL
    always @(negedge clk) launch<=rst_n && phase==5;
    `else
    // Overapproximate the opposite-edge launch for single-clock safety.
    always @* launch=$anyseq;
    `endif
    always @(posedge clk) begin
        if(!rst_n) begin
            cfg_subcycle_en<=0; cfg_deskew_en<=0; phase<=0; valid<=0;
            cal_taps_per_clk<=0; deskew_offset_taps<=0; count<=0;
            loop_mode<=0; range_error<=0;
        end else if(run) begin
            phase<=0;
        end else if(!busy) begin
            if(write_cfg) begin
                cfg_subcycle_en<=control[0]; cfg_deskew_en<=control[1];
            end
            if(start && cfg_subcycle_en && permit) begin
                phase<=1; loop_mode<=0; valid<=0; range_error<=0;
                deskew_offset_taps<=0;
            end
        end else if(phase==5) begin
            snapshot<=sc_ref_line;
            count<=0; phase<=6;
        end else if(phase>=6) begin
            snapshot<={1'b0,snapshot[111:1]};
            count<=total[6:0];
            if(phase==117) begin
                if(total==0 || total==112 || (loop_mode && total>cal_taps_per_clk>>1)) begin
                    phase<=0; valid<=0; range_error<=1;
                end else if(!loop_mode) begin
                    cal_taps_per_clk<={total[6:0],1'b0};
                    loop_mode<=cfg_deskew_en;
                    phase<=cfg_deskew_en ? 7'd1 : 7'd0;
                    valid<=!cfg_deskew_en;
                end else begin
                    deskew_offset_taps<=(cal_taps_per_clk>>1)-total;
                    valid<=1; phase<=0;
                end
            end else phase<=phase+1'b1;
        end else phase<=phase+1'b1;
    end

    // Named structural instances survive flattening. The SIM/FORMAL view
    // has the same topology, with optional testbench per-buffer delay.
`ifdef SYNTHESIS
    (* keep, dont_touch *) sg13cmos5l_buf_1 sc_tx_0 (.A(send),.X(sc_tx_line[0]));
    (* keep, dont_touch *) sg13cmos5l_buf_1 sc_tx_1 (.A(sc_tx_line[0]),.X(sc_tx_line[1]));
    (* keep, dont_touch *) sg13cmos5l_buf_1 sc_tx_2 (.A(sc_tx_line[1]),.X(sc_tx_line[2]));
    (* keep, dont_touch *) sg13cmos5l_buf_1 sc_tx_3 (.A(sc_tx_line[2]),.X(sc_tx_line[3]));
    (* keep, dont_touch *) sg13cmos5l_buf_1 sc_tx_4 (.A(sc_tx_line[3]),.X(sc_tx_line[4]));
    (* keep, dont_touch *) sg13cmos5l_buf_1 sc_tx_5 (.A(sc_tx_line[4]),.X(sc_tx_line[5]));
    (* keep, dont_touch *) sg13cmos5l_buf_1 sc_tx_6 (.A(sc_tx_line[5]),.X(sc_tx_line[6]));
    (* keep, dont_touch *) sg13cmos5l_buf_1 sc_tx_7 (.A(sc_tx_line[6]),.X(sc_tx_line[7]));
    (* keep, dont_touch *) sg13cmos5l_buf_1 sc_tx_8 (.A(sc_tx_line[7]),.X(sc_tx_line[8]));
    (* keep, dont_touch *) sg13cmos5l_buf_1 sc_tx_9 (.A(sc_tx_line[8]),.X(sc_tx_line[9]));
    (* keep, dont_touch *) sg13cmos5l_buf_1 sc_tx_10 (.A(sc_tx_line[9]),.X(sc_tx_line[10]));
    (* keep, dont_touch *) sg13cmos5l_buf_1 sc_tx_11 (.A(sc_tx_line[10]),.X(sc_tx_line[11]));
    (* keep, dont_touch *) sg13cmos5l_buf_1 sc_tx_12 (.A(sc_tx_line[11]),.X(sc_tx_line[12]));
    (* keep, dont_touch *) sg13cmos5l_buf_1 sc_tx_13 (.A(sc_tx_line[12]),.X(sc_tx_line[13]));
    (* keep, dont_touch *) sg13cmos5l_buf_1 sc_tx_14 (.A(sc_tx_line[13]),.X(sc_tx_line[14]));
    (* keep, dont_touch *) sg13cmos5l_buf_1 sc_tx_15 (.A(sc_tx_line[14]),.X(sc_tx_line[15]));
    (* keep, dont_touch *) sg13cmos5l_buf_1 sc_tx_16 (.A(sc_tx_line[15]),.X(sc_tx_line[16]));
    (* keep, dont_touch *) sg13cmos5l_buf_1 sc_tx_17 (.A(sc_tx_line[16]),.X(sc_tx_line[17]));
    (* keep, dont_touch *) sg13cmos5l_buf_1 sc_tx_18 (.A(sc_tx_line[17]),.X(sc_tx_line[18]));
    (* keep, dont_touch *) sg13cmos5l_buf_1 sc_tx_19 (.A(sc_tx_line[18]),.X(sc_tx_line[19]));
    (* keep, dont_touch *) sg13cmos5l_buf_1 sc_tx_20 (.A(sc_tx_line[19]),.X(sc_tx_line[20]));
    (* keep, dont_touch *) sg13cmos5l_buf_1 sc_tx_21 (.A(sc_tx_line[20]),.X(sc_tx_line[21]));
    (* keep, dont_touch *) sg13cmos5l_buf_1 sc_tx_22 (.A(sc_tx_line[21]),.X(sc_tx_line[22]));
    (* keep, dont_touch *) sg13cmos5l_buf_1 sc_tx_23 (.A(sc_tx_line[22]),.X(sc_tx_line[23]));
    (* keep, dont_touch *) sg13cmos5l_buf_1 sc_tx_24 (.A(sc_tx_line[23]),.X(sc_tx_line[24]));
    (* keep, dont_touch *) sg13cmos5l_buf_1 sc_tx_25 (.A(sc_tx_line[24]),.X(sc_tx_line[25]));
    (* keep, dont_touch *) sg13cmos5l_buf_1 sc_tx_26 (.A(sc_tx_line[25]),.X(sc_tx_line[26]));
    (* keep, dont_touch *) sg13cmos5l_buf_1 sc_tx_27 (.A(sc_tx_line[26]),.X(sc_tx_line[27]));
    (* keep, dont_touch *) sg13cmos5l_buf_1 sc_tx_28 (.A(sc_tx_line[27]),.X(sc_tx_line[28]));
    (* keep, dont_touch *) sg13cmos5l_buf_1 sc_tx_29 (.A(sc_tx_line[28]),.X(sc_tx_line[29]));
    (* keep, dont_touch *) sg13cmos5l_buf_1 sc_tx_30 (.A(sc_tx_line[29]),.X(sc_tx_line[30]));
    (* keep, dont_touch *) sg13cmos5l_buf_1 sc_tx_31 (.A(sc_tx_line[30]),.X(sc_tx_line[31]));
    // Isolate the long, repairable feed from the protected measured line.
    wire sc_entry;
    (* keep *) sg13cmos5l_buf_8 sc_feed (.A(cal_source),.X(sc_entry));
    (* keep, dont_touch *) sg13cmos5l_buf_1 sc_ref_0 (.A(sc_entry),.X(sc_ref_line[0]));
    (* keep, dont_touch *) sg13cmos5l_buf_1 sc_ref_1 (.A(sc_ref_line[0]),.X(sc_ref_line[1]));
    (* keep, dont_touch *) sg13cmos5l_buf_1 sc_ref_2 (.A(sc_ref_line[1]),.X(sc_ref_line[2]));
    (* keep, dont_touch *) sg13cmos5l_buf_1 sc_ref_3 (.A(sc_ref_line[2]),.X(sc_ref_line[3]));
    (* keep, dont_touch *) sg13cmos5l_buf_1 sc_ref_4 (.A(sc_ref_line[3]),.X(sc_ref_line[4]));
    (* keep, dont_touch *) sg13cmos5l_buf_1 sc_ref_5 (.A(sc_ref_line[4]),.X(sc_ref_line[5]));
    (* keep, dont_touch *) sg13cmos5l_buf_1 sc_ref_6 (.A(sc_ref_line[5]),.X(sc_ref_line[6]));
    (* keep, dont_touch *) sg13cmos5l_buf_1 sc_ref_7 (.A(sc_ref_line[6]),.X(sc_ref_line[7]));
    (* keep, dont_touch *) sg13cmos5l_buf_1 sc_ref_8 (.A(sc_ref_line[7]),.X(sc_ref_line[8]));
    (* keep, dont_touch *) sg13cmos5l_buf_1 sc_ref_9 (.A(sc_ref_line[8]),.X(sc_ref_line[9]));
    (* keep, dont_touch *) sg13cmos5l_buf_1 sc_ref_10 (.A(sc_ref_line[9]),.X(sc_ref_line[10]));
    (* keep, dont_touch *) sg13cmos5l_buf_1 sc_ref_11 (.A(sc_ref_line[10]),.X(sc_ref_line[11]));
    (* keep, dont_touch *) sg13cmos5l_buf_1 sc_ref_12 (.A(sc_ref_line[11]),.X(sc_ref_line[12]));
    (* keep, dont_touch *) sg13cmos5l_buf_1 sc_ref_13 (.A(sc_ref_line[12]),.X(sc_ref_line[13]));
    (* keep, dont_touch *) sg13cmos5l_buf_1 sc_ref_14 (.A(sc_ref_line[13]),.X(sc_ref_line[14]));
    (* keep, dont_touch *) sg13cmos5l_buf_1 sc_ref_15 (.A(sc_ref_line[14]),.X(sc_ref_line[15]));
    (* keep, dont_touch *) sg13cmos5l_buf_1 sc_ref_16 (.A(sc_ref_line[15]),.X(sc_ref_line[16]));
    (* keep, dont_touch *) sg13cmos5l_buf_1 sc_ref_17 (.A(sc_ref_line[16]),.X(sc_ref_line[17]));
    (* keep, dont_touch *) sg13cmos5l_buf_1 sc_ref_18 (.A(sc_ref_line[17]),.X(sc_ref_line[18]));
    (* keep, dont_touch *) sg13cmos5l_buf_1 sc_ref_19 (.A(sc_ref_line[18]),.X(sc_ref_line[19]));
    (* keep, dont_touch *) sg13cmos5l_buf_1 sc_ref_20 (.A(sc_ref_line[19]),.X(sc_ref_line[20]));
    (* keep, dont_touch *) sg13cmos5l_buf_1 sc_ref_21 (.A(sc_ref_line[20]),.X(sc_ref_line[21]));
    (* keep, dont_touch *) sg13cmos5l_buf_1 sc_ref_22 (.A(sc_ref_line[21]),.X(sc_ref_line[22]));
    (* keep, dont_touch *) sg13cmos5l_buf_1 sc_ref_23 (.A(sc_ref_line[22]),.X(sc_ref_line[23]));
    (* keep, dont_touch *) sg13cmos5l_buf_1 sc_ref_24 (.A(sc_ref_line[23]),.X(sc_ref_line[24]));
    (* keep, dont_touch *) sg13cmos5l_buf_1 sc_ref_25 (.A(sc_ref_line[24]),.X(sc_ref_line[25]));
    (* keep, dont_touch *) sg13cmos5l_buf_1 sc_ref_26 (.A(sc_ref_line[25]),.X(sc_ref_line[26]));
    (* keep, dont_touch *) sg13cmos5l_buf_1 sc_ref_27 (.A(sc_ref_line[26]),.X(sc_ref_line[27]));
    (* keep, dont_touch *) sg13cmos5l_buf_1 sc_ref_28 (.A(sc_ref_line[27]),.X(sc_ref_line[28]));
    (* keep, dont_touch *) sg13cmos5l_buf_1 sc_ref_29 (.A(sc_ref_line[28]),.X(sc_ref_line[29]));
    (* keep, dont_touch *) sg13cmos5l_buf_1 sc_ref_30 (.A(sc_ref_line[29]),.X(sc_ref_line[30]));
    (* keep, dont_touch *) sg13cmos5l_buf_1 sc_ref_31 (.A(sc_ref_line[30]),.X(sc_ref_line[31]));
    (* keep, dont_touch *) sg13cmos5l_buf_1 sc_ref_32 (.A(sc_ref_line[31]),.X(sc_ref_line[32]));
    (* keep, dont_touch *) sg13cmos5l_buf_1 sc_ref_33 (.A(sc_ref_line[32]),.X(sc_ref_line[33]));
    (* keep, dont_touch *) sg13cmos5l_buf_1 sc_ref_34 (.A(sc_ref_line[33]),.X(sc_ref_line[34]));
    (* keep, dont_touch *) sg13cmos5l_buf_1 sc_ref_35 (.A(sc_ref_line[34]),.X(sc_ref_line[35]));
    (* keep, dont_touch *) sg13cmos5l_buf_1 sc_ref_36 (.A(sc_ref_line[35]),.X(sc_ref_line[36]));
    (* keep, dont_touch *) sg13cmos5l_buf_1 sc_ref_37 (.A(sc_ref_line[36]),.X(sc_ref_line[37]));
    (* keep, dont_touch *) sg13cmos5l_buf_1 sc_ref_38 (.A(sc_ref_line[37]),.X(sc_ref_line[38]));
    (* keep, dont_touch *) sg13cmos5l_buf_1 sc_ref_39 (.A(sc_ref_line[38]),.X(sc_ref_line[39]));
    (* keep, dont_touch *) sg13cmos5l_buf_1 sc_ref_40 (.A(sc_ref_line[39]),.X(sc_ref_line[40]));
    (* keep, dont_touch *) sg13cmos5l_buf_1 sc_ref_41 (.A(sc_ref_line[40]),.X(sc_ref_line[41]));
    (* keep, dont_touch *) sg13cmos5l_buf_1 sc_ref_42 (.A(sc_ref_line[41]),.X(sc_ref_line[42]));
    (* keep, dont_touch *) sg13cmos5l_buf_1 sc_ref_43 (.A(sc_ref_line[42]),.X(sc_ref_line[43]));
    (* keep, dont_touch *) sg13cmos5l_buf_1 sc_ref_44 (.A(sc_ref_line[43]),.X(sc_ref_line[44]));
    (* keep, dont_touch *) sg13cmos5l_buf_1 sc_ref_45 (.A(sc_ref_line[44]),.X(sc_ref_line[45]));
    (* keep, dont_touch *) sg13cmos5l_buf_1 sc_ref_46 (.A(sc_ref_line[45]),.X(sc_ref_line[46]));
    (* keep, dont_touch *) sg13cmos5l_buf_1 sc_ref_47 (.A(sc_ref_line[46]),.X(sc_ref_line[47]));
    (* keep, dont_touch *) sg13cmos5l_buf_1 sc_ref_48 (.A(sc_ref_line[47]),.X(sc_ref_line[48]));
    (* keep, dont_touch *) sg13cmos5l_buf_1 sc_ref_49 (.A(sc_ref_line[48]),.X(sc_ref_line[49]));
    (* keep, dont_touch *) sg13cmos5l_buf_1 sc_ref_50 (.A(sc_ref_line[49]),.X(sc_ref_line[50]));
    (* keep, dont_touch *) sg13cmos5l_buf_1 sc_ref_51 (.A(sc_ref_line[50]),.X(sc_ref_line[51]));
    (* keep, dont_touch *) sg13cmos5l_buf_1 sc_ref_52 (.A(sc_ref_line[51]),.X(sc_ref_line[52]));
    (* keep, dont_touch *) sg13cmos5l_buf_1 sc_ref_53 (.A(sc_ref_line[52]),.X(sc_ref_line[53]));
    (* keep, dont_touch *) sg13cmos5l_buf_1 sc_ref_54 (.A(sc_ref_line[53]),.X(sc_ref_line[54]));
    (* keep, dont_touch *) sg13cmos5l_buf_1 sc_ref_55 (.A(sc_ref_line[54]),.X(sc_ref_line[55]));
    (* keep, dont_touch *) sg13cmos5l_buf_1 sc_ref_56 (.A(sc_ref_line[55]),.X(sc_ref_line[56]));
    (* keep, dont_touch *) sg13cmos5l_buf_1 sc_ref_57 (.A(sc_ref_line[56]),.X(sc_ref_line[57]));
    (* keep, dont_touch *) sg13cmos5l_buf_1 sc_ref_58 (.A(sc_ref_line[57]),.X(sc_ref_line[58]));
    (* keep, dont_touch *) sg13cmos5l_buf_1 sc_ref_59 (.A(sc_ref_line[58]),.X(sc_ref_line[59]));
    (* keep, dont_touch *) sg13cmos5l_buf_1 sc_ref_60 (.A(sc_ref_line[59]),.X(sc_ref_line[60]));
    (* keep, dont_touch *) sg13cmos5l_buf_1 sc_ref_61 (.A(sc_ref_line[60]),.X(sc_ref_line[61]));
    (* keep, dont_touch *) sg13cmos5l_buf_1 sc_ref_62 (.A(sc_ref_line[61]),.X(sc_ref_line[62]));
    (* keep, dont_touch *) sg13cmos5l_buf_1 sc_ref_63 (.A(sc_ref_line[62]),.X(sc_ref_line[63]));
    (* keep, dont_touch *) sg13cmos5l_buf_1 sc_ref_64 (.A(sc_ref_line[63]),.X(sc_ref_line[64]));
    (* keep, dont_touch *) sg13cmos5l_buf_1 sc_ref_65 (.A(sc_ref_line[64]),.X(sc_ref_line[65]));
    (* keep, dont_touch *) sg13cmos5l_buf_1 sc_ref_66 (.A(sc_ref_line[65]),.X(sc_ref_line[66]));
    (* keep, dont_touch *) sg13cmos5l_buf_1 sc_ref_67 (.A(sc_ref_line[66]),.X(sc_ref_line[67]));
    (* keep, dont_touch *) sg13cmos5l_buf_1 sc_ref_68 (.A(sc_ref_line[67]),.X(sc_ref_line[68]));
    (* keep, dont_touch *) sg13cmos5l_buf_1 sc_ref_69 (.A(sc_ref_line[68]),.X(sc_ref_line[69]));
    (* keep, dont_touch *) sg13cmos5l_buf_1 sc_ref_70 (.A(sc_ref_line[69]),.X(sc_ref_line[70]));
    (* keep, dont_touch *) sg13cmos5l_buf_1 sc_ref_71 (.A(sc_ref_line[70]),.X(sc_ref_line[71]));
    (* keep, dont_touch *) sg13cmos5l_buf_1 sc_ref_72 (.A(sc_ref_line[71]),.X(sc_ref_line[72]));
    (* keep, dont_touch *) sg13cmos5l_buf_1 sc_ref_73 (.A(sc_ref_line[72]),.X(sc_ref_line[73]));
    (* keep, dont_touch *) sg13cmos5l_buf_1 sc_ref_74 (.A(sc_ref_line[73]),.X(sc_ref_line[74]));
    (* keep, dont_touch *) sg13cmos5l_buf_1 sc_ref_75 (.A(sc_ref_line[74]),.X(sc_ref_line[75]));
    (* keep, dont_touch *) sg13cmos5l_buf_1 sc_ref_76 (.A(sc_ref_line[75]),.X(sc_ref_line[76]));
    (* keep, dont_touch *) sg13cmos5l_buf_1 sc_ref_77 (.A(sc_ref_line[76]),.X(sc_ref_line[77]));
    (* keep, dont_touch *) sg13cmos5l_buf_1 sc_ref_78 (.A(sc_ref_line[77]),.X(sc_ref_line[78]));
    (* keep, dont_touch *) sg13cmos5l_buf_1 sc_ref_79 (.A(sc_ref_line[78]),.X(sc_ref_line[79]));
    (* keep, dont_touch *) sg13cmos5l_buf_1 sc_ref_80 (.A(sc_ref_line[79]),.X(sc_ref_line[80]));
    (* keep, dont_touch *) sg13cmos5l_buf_1 sc_ref_81 (.A(sc_ref_line[80]),.X(sc_ref_line[81]));
    (* keep, dont_touch *) sg13cmos5l_buf_1 sc_ref_82 (.A(sc_ref_line[81]),.X(sc_ref_line[82]));
    (* keep, dont_touch *) sg13cmos5l_buf_1 sc_ref_83 (.A(sc_ref_line[82]),.X(sc_ref_line[83]));
    (* keep, dont_touch *) sg13cmos5l_buf_1 sc_ref_84 (.A(sc_ref_line[83]),.X(sc_ref_line[84]));
    (* keep, dont_touch *) sg13cmos5l_buf_1 sc_ref_85 (.A(sc_ref_line[84]),.X(sc_ref_line[85]));
    (* keep, dont_touch *) sg13cmos5l_buf_1 sc_ref_86 (.A(sc_ref_line[85]),.X(sc_ref_line[86]));
    (* keep, dont_touch *) sg13cmos5l_buf_1 sc_ref_87 (.A(sc_ref_line[86]),.X(sc_ref_line[87]));
    (* keep, dont_touch *) sg13cmos5l_buf_1 sc_ref_88 (.A(sc_ref_line[87]),.X(sc_ref_line[88]));
    (* keep, dont_touch *) sg13cmos5l_buf_1 sc_ref_89 (.A(sc_ref_line[88]),.X(sc_ref_line[89]));
    (* keep, dont_touch *) sg13cmos5l_buf_1 sc_ref_90 (.A(sc_ref_line[89]),.X(sc_ref_line[90]));
    (* keep, dont_touch *) sg13cmos5l_buf_1 sc_ref_91 (.A(sc_ref_line[90]),.X(sc_ref_line[91]));
    (* keep, dont_touch *) sg13cmos5l_buf_1 sc_ref_92 (.A(sc_ref_line[91]),.X(sc_ref_line[92]));
    (* keep, dont_touch *) sg13cmos5l_buf_1 sc_ref_93 (.A(sc_ref_line[92]),.X(sc_ref_line[93]));
    (* keep, dont_touch *) sg13cmos5l_buf_1 sc_ref_94 (.A(sc_ref_line[93]),.X(sc_ref_line[94]));
    (* keep, dont_touch *) sg13cmos5l_buf_1 sc_ref_95 (.A(sc_ref_line[94]),.X(sc_ref_line[95]));
    (* keep, dont_touch *) sg13cmos5l_buf_1 sc_ref_96 (.A(sc_ref_line[95]),.X(sc_ref_line[96]));
    (* keep, dont_touch *) sg13cmos5l_buf_1 sc_ref_97 (.A(sc_ref_line[96]),.X(sc_ref_line[97]));
    (* keep, dont_touch *) sg13cmos5l_buf_1 sc_ref_98 (.A(sc_ref_line[97]),.X(sc_ref_line[98]));
    (* keep, dont_touch *) sg13cmos5l_buf_1 sc_ref_99 (.A(sc_ref_line[98]),.X(sc_ref_line[99]));
    (* keep, dont_touch *) sg13cmos5l_buf_1 sc_ref_100 (.A(sc_ref_line[99]),.X(sc_ref_line[100]));
    (* keep, dont_touch *) sg13cmos5l_buf_1 sc_ref_101 (.A(sc_ref_line[100]),.X(sc_ref_line[101]));
    (* keep, dont_touch *) sg13cmos5l_buf_1 sc_ref_102 (.A(sc_ref_line[101]),.X(sc_ref_line[102]));
    (* keep, dont_touch *) sg13cmos5l_buf_1 sc_ref_103 (.A(sc_ref_line[102]),.X(sc_ref_line[103]));
    (* keep, dont_touch *) sg13cmos5l_buf_1 sc_ref_104 (.A(sc_ref_line[103]),.X(sc_ref_line[104]));
    (* keep, dont_touch *) sg13cmos5l_buf_1 sc_ref_105 (.A(sc_ref_line[104]),.X(sc_ref_line[105]));
    (* keep, dont_touch *) sg13cmos5l_buf_1 sc_ref_106 (.A(sc_ref_line[105]),.X(sc_ref_line[106]));
    (* keep, dont_touch *) sg13cmos5l_buf_1 sc_ref_107 (.A(sc_ref_line[106]),.X(sc_ref_line[107]));
    (* keep, dont_touch *) sg13cmos5l_buf_1 sc_ref_108 (.A(sc_ref_line[107]),.X(sc_ref_line[108]));
    (* keep, dont_touch *) sg13cmos5l_buf_1 sc_ref_109 (.A(sc_ref_line[108]),.X(sc_ref_line[109]));
    (* keep, dont_touch *) sg13cmos5l_buf_1 sc_ref_110 (.A(sc_ref_line[109]),.X(sc_ref_line[110]));
    (* keep, dont_touch *) sg13cmos5l_buf_1 sc_ref_111 (.A(sc_ref_line[110]),.X(sc_ref_line[111]));
    (* keep, dont_touch *) sg13cmos5l_mux2_1 sc_mux_0 (.A0(sc_tx_line[0]),.A1(sc_tx_line[1]),.S(selected[0]),.X(sc_mux_line[0]));
    (* keep, dont_touch *) sg13cmos5l_mux2_1 sc_mux_1 (.A0(sc_tx_line[2]),.A1(sc_tx_line[3]),.S(selected[0]),.X(sc_mux_line[1]));
    (* keep, dont_touch *) sg13cmos5l_mux2_1 sc_mux_2 (.A0(sc_tx_line[4]),.A1(sc_tx_line[5]),.S(selected[0]),.X(sc_mux_line[2]));
    (* keep, dont_touch *) sg13cmos5l_mux2_1 sc_mux_3 (.A0(sc_tx_line[6]),.A1(sc_tx_line[7]),.S(selected[0]),.X(sc_mux_line[3]));
    (* keep, dont_touch *) sg13cmos5l_mux2_1 sc_mux_4 (.A0(sc_tx_line[8]),.A1(sc_tx_line[9]),.S(selected[0]),.X(sc_mux_line[4]));
    (* keep, dont_touch *) sg13cmos5l_mux2_1 sc_mux_5 (.A0(sc_tx_line[10]),.A1(sc_tx_line[11]),.S(selected[0]),.X(sc_mux_line[5]));
    (* keep, dont_touch *) sg13cmos5l_mux2_1 sc_mux_6 (.A0(sc_tx_line[12]),.A1(sc_tx_line[13]),.S(selected[0]),.X(sc_mux_line[6]));
    (* keep, dont_touch *) sg13cmos5l_mux2_1 sc_mux_7 (.A0(sc_tx_line[14]),.A1(sc_tx_line[15]),.S(selected[0]),.X(sc_mux_line[7]));
    (* keep, dont_touch *) sg13cmos5l_mux2_1 sc_mux_8 (.A0(sc_tx_line[16]),.A1(sc_tx_line[17]),.S(selected[0]),.X(sc_mux_line[8]));
    (* keep, dont_touch *) sg13cmos5l_mux2_1 sc_mux_9 (.A0(sc_tx_line[18]),.A1(sc_tx_line[19]),.S(selected[0]),.X(sc_mux_line[9]));
    (* keep, dont_touch *) sg13cmos5l_mux2_1 sc_mux_10 (.A0(sc_tx_line[20]),.A1(sc_tx_line[21]),.S(selected[0]),.X(sc_mux_line[10]));
    (* keep, dont_touch *) sg13cmos5l_mux2_1 sc_mux_11 (.A0(sc_tx_line[22]),.A1(sc_tx_line[23]),.S(selected[0]),.X(sc_mux_line[11]));
    (* keep, dont_touch *) sg13cmos5l_mux2_1 sc_mux_12 (.A0(sc_tx_line[24]),.A1(sc_tx_line[25]),.S(selected[0]),.X(sc_mux_line[12]));
    (* keep, dont_touch *) sg13cmos5l_mux2_1 sc_mux_13 (.A0(sc_tx_line[26]),.A1(sc_tx_line[27]),.S(selected[0]),.X(sc_mux_line[13]));
    (* keep, dont_touch *) sg13cmos5l_mux2_1 sc_mux_14 (.A0(sc_tx_line[28]),.A1(sc_tx_line[29]),.S(selected[0]),.X(sc_mux_line[14]));
    (* keep, dont_touch *) sg13cmos5l_mux2_1 sc_mux_15 (.A0(sc_tx_line[30]),.A1(sc_tx_line[31]),.S(selected[0]),.X(sc_mux_line[15]));
    (* keep, dont_touch *) sg13cmos5l_mux2_1 sc_mux_16 (.A0(sc_mux_line[0]),.A1(sc_mux_line[1]),.S(selected[1]),.X(sc_mux_line[16]));
    (* keep, dont_touch *) sg13cmos5l_mux2_1 sc_mux_17 (.A0(sc_mux_line[2]),.A1(sc_mux_line[3]),.S(selected[1]),.X(sc_mux_line[17]));
    (* keep, dont_touch *) sg13cmos5l_mux2_1 sc_mux_18 (.A0(sc_mux_line[4]),.A1(sc_mux_line[5]),.S(selected[1]),.X(sc_mux_line[18]));
    (* keep, dont_touch *) sg13cmos5l_mux2_1 sc_mux_19 (.A0(sc_mux_line[6]),.A1(sc_mux_line[7]),.S(selected[1]),.X(sc_mux_line[19]));
    (* keep, dont_touch *) sg13cmos5l_mux2_1 sc_mux_20 (.A0(sc_mux_line[8]),.A1(sc_mux_line[9]),.S(selected[1]),.X(sc_mux_line[20]));
    (* keep, dont_touch *) sg13cmos5l_mux2_1 sc_mux_21 (.A0(sc_mux_line[10]),.A1(sc_mux_line[11]),.S(selected[1]),.X(sc_mux_line[21]));
    (* keep, dont_touch *) sg13cmos5l_mux2_1 sc_mux_22 (.A0(sc_mux_line[12]),.A1(sc_mux_line[13]),.S(selected[1]),.X(sc_mux_line[22]));
    (* keep, dont_touch *) sg13cmos5l_mux2_1 sc_mux_23 (.A0(sc_mux_line[14]),.A1(sc_mux_line[15]),.S(selected[1]),.X(sc_mux_line[23]));
    (* keep, dont_touch *) sg13cmos5l_mux2_1 sc_mux_24 (.A0(sc_mux_line[16]),.A1(sc_mux_line[17]),.S(selected[2]),.X(sc_mux_line[24]));
    (* keep, dont_touch *) sg13cmos5l_mux2_1 sc_mux_25 (.A0(sc_mux_line[18]),.A1(sc_mux_line[19]),.S(selected[2]),.X(sc_mux_line[25]));
    (* keep, dont_touch *) sg13cmos5l_mux2_1 sc_mux_26 (.A0(sc_mux_line[20]),.A1(sc_mux_line[21]),.S(selected[2]),.X(sc_mux_line[26]));
    (* keep, dont_touch *) sg13cmos5l_mux2_1 sc_mux_27 (.A0(sc_mux_line[22]),.A1(sc_mux_line[23]),.S(selected[2]),.X(sc_mux_line[27]));
    (* keep, dont_touch *) sg13cmos5l_mux2_1 sc_mux_28 (.A0(sc_mux_line[24]),.A1(sc_mux_line[25]),.S(selected[3]),.X(sc_mux_line[28]));
    (* keep, dont_touch *) sg13cmos5l_mux2_1 sc_mux_29 (.A0(sc_mux_line[26]),.A1(sc_mux_line[27]),.S(selected[3]),.X(sc_mux_line[29]));
    (* keep, dont_touch *) sg13cmos5l_mux2_1 sc_mux_30 (.A0(sc_mux_line[28]),.A1(sc_mux_line[29]),.S(selected[4]),.X(sc_mux_line[30]));
`else
`ifdef SC_PS
`define SC_DELAY #(`SC_PS)
`else
`define SC_DELAY
`endif
    assign `SC_DELAY sc_tx_line[0]=send;
    assign `SC_DELAY sc_tx_line[1]=sc_tx_line[0];
    assign `SC_DELAY sc_tx_line[2]=sc_tx_line[1];
    assign `SC_DELAY sc_tx_line[3]=sc_tx_line[2];
    assign `SC_DELAY sc_tx_line[4]=sc_tx_line[3];
    assign `SC_DELAY sc_tx_line[5]=sc_tx_line[4];
    assign `SC_DELAY sc_tx_line[6]=sc_tx_line[5];
    assign `SC_DELAY sc_tx_line[7]=sc_tx_line[6];
    assign `SC_DELAY sc_tx_line[8]=sc_tx_line[7];
    assign `SC_DELAY sc_tx_line[9]=sc_tx_line[8];
    assign `SC_DELAY sc_tx_line[10]=sc_tx_line[9];
    assign `SC_DELAY sc_tx_line[11]=sc_tx_line[10];
    assign `SC_DELAY sc_tx_line[12]=sc_tx_line[11];
    assign `SC_DELAY sc_tx_line[13]=sc_tx_line[12];
    assign `SC_DELAY sc_tx_line[14]=sc_tx_line[13];
    assign `SC_DELAY sc_tx_line[15]=sc_tx_line[14];
    assign `SC_DELAY sc_tx_line[16]=sc_tx_line[15];
    assign `SC_DELAY sc_tx_line[17]=sc_tx_line[16];
    assign `SC_DELAY sc_tx_line[18]=sc_tx_line[17];
    assign `SC_DELAY sc_tx_line[19]=sc_tx_line[18];
    assign `SC_DELAY sc_tx_line[20]=sc_tx_line[19];
    assign `SC_DELAY sc_tx_line[21]=sc_tx_line[20];
    assign `SC_DELAY sc_tx_line[22]=sc_tx_line[21];
    assign `SC_DELAY sc_tx_line[23]=sc_tx_line[22];
    assign `SC_DELAY sc_tx_line[24]=sc_tx_line[23];
    assign `SC_DELAY sc_tx_line[25]=sc_tx_line[24];
    assign `SC_DELAY sc_tx_line[26]=sc_tx_line[25];
    assign `SC_DELAY sc_tx_line[27]=sc_tx_line[26];
    assign `SC_DELAY sc_tx_line[28]=sc_tx_line[27];
    assign `SC_DELAY sc_tx_line[29]=sc_tx_line[28];
    assign `SC_DELAY sc_tx_line[30]=sc_tx_line[29];
    assign `SC_DELAY sc_tx_line[31]=sc_tx_line[30];
    assign `SC_DELAY sc_ref_line[0]=cal_source;
    assign `SC_DELAY sc_ref_line[1]=sc_ref_line[0];
    assign `SC_DELAY sc_ref_line[2]=sc_ref_line[1];
    assign `SC_DELAY sc_ref_line[3]=sc_ref_line[2];
    assign `SC_DELAY sc_ref_line[4]=sc_ref_line[3];
    assign `SC_DELAY sc_ref_line[5]=sc_ref_line[4];
    assign `SC_DELAY sc_ref_line[6]=sc_ref_line[5];
    assign `SC_DELAY sc_ref_line[7]=sc_ref_line[6];
    assign `SC_DELAY sc_ref_line[8]=sc_ref_line[7];
    assign `SC_DELAY sc_ref_line[9]=sc_ref_line[8];
    assign `SC_DELAY sc_ref_line[10]=sc_ref_line[9];
    assign `SC_DELAY sc_ref_line[11]=sc_ref_line[10];
    assign `SC_DELAY sc_ref_line[12]=sc_ref_line[11];
    assign `SC_DELAY sc_ref_line[13]=sc_ref_line[12];
    assign `SC_DELAY sc_ref_line[14]=sc_ref_line[13];
    assign `SC_DELAY sc_ref_line[15]=sc_ref_line[14];
    assign `SC_DELAY sc_ref_line[16]=sc_ref_line[15];
    assign `SC_DELAY sc_ref_line[17]=sc_ref_line[16];
    assign `SC_DELAY sc_ref_line[18]=sc_ref_line[17];
    assign `SC_DELAY sc_ref_line[19]=sc_ref_line[18];
    assign `SC_DELAY sc_ref_line[20]=sc_ref_line[19];
    assign `SC_DELAY sc_ref_line[21]=sc_ref_line[20];
    assign `SC_DELAY sc_ref_line[22]=sc_ref_line[21];
    assign `SC_DELAY sc_ref_line[23]=sc_ref_line[22];
    assign `SC_DELAY sc_ref_line[24]=sc_ref_line[23];
    assign `SC_DELAY sc_ref_line[25]=sc_ref_line[24];
    assign `SC_DELAY sc_ref_line[26]=sc_ref_line[25];
    assign `SC_DELAY sc_ref_line[27]=sc_ref_line[26];
    assign `SC_DELAY sc_ref_line[28]=sc_ref_line[27];
    assign `SC_DELAY sc_ref_line[29]=sc_ref_line[28];
    assign `SC_DELAY sc_ref_line[30]=sc_ref_line[29];
    assign `SC_DELAY sc_ref_line[31]=sc_ref_line[30];
    assign `SC_DELAY sc_ref_line[32]=sc_ref_line[31];
    assign `SC_DELAY sc_ref_line[33]=sc_ref_line[32];
    assign `SC_DELAY sc_ref_line[34]=sc_ref_line[33];
    assign `SC_DELAY sc_ref_line[35]=sc_ref_line[34];
    assign `SC_DELAY sc_ref_line[36]=sc_ref_line[35];
    assign `SC_DELAY sc_ref_line[37]=sc_ref_line[36];
    assign `SC_DELAY sc_ref_line[38]=sc_ref_line[37];
    assign `SC_DELAY sc_ref_line[39]=sc_ref_line[38];
    assign `SC_DELAY sc_ref_line[40]=sc_ref_line[39];
    assign `SC_DELAY sc_ref_line[41]=sc_ref_line[40];
    assign `SC_DELAY sc_ref_line[42]=sc_ref_line[41];
    assign `SC_DELAY sc_ref_line[43]=sc_ref_line[42];
    assign `SC_DELAY sc_ref_line[44]=sc_ref_line[43];
    assign `SC_DELAY sc_ref_line[45]=sc_ref_line[44];
    assign `SC_DELAY sc_ref_line[46]=sc_ref_line[45];
    assign `SC_DELAY sc_ref_line[47]=sc_ref_line[46];
    assign `SC_DELAY sc_ref_line[48]=sc_ref_line[47];
    assign `SC_DELAY sc_ref_line[49]=sc_ref_line[48];
    assign `SC_DELAY sc_ref_line[50]=sc_ref_line[49];
    assign `SC_DELAY sc_ref_line[51]=sc_ref_line[50];
    assign `SC_DELAY sc_ref_line[52]=sc_ref_line[51];
    assign `SC_DELAY sc_ref_line[53]=sc_ref_line[52];
    assign `SC_DELAY sc_ref_line[54]=sc_ref_line[53];
    assign `SC_DELAY sc_ref_line[55]=sc_ref_line[54];
    assign `SC_DELAY sc_ref_line[56]=sc_ref_line[55];
    assign `SC_DELAY sc_ref_line[57]=sc_ref_line[56];
    assign `SC_DELAY sc_ref_line[58]=sc_ref_line[57];
    assign `SC_DELAY sc_ref_line[59]=sc_ref_line[58];
    assign `SC_DELAY sc_ref_line[60]=sc_ref_line[59];
    assign `SC_DELAY sc_ref_line[61]=sc_ref_line[60];
    assign `SC_DELAY sc_ref_line[62]=sc_ref_line[61];
    assign `SC_DELAY sc_ref_line[63]=sc_ref_line[62];
    assign `SC_DELAY sc_ref_line[64]=sc_ref_line[63];
    assign `SC_DELAY sc_ref_line[65]=sc_ref_line[64];
    assign `SC_DELAY sc_ref_line[66]=sc_ref_line[65];
    assign `SC_DELAY sc_ref_line[67]=sc_ref_line[66];
    assign `SC_DELAY sc_ref_line[68]=sc_ref_line[67];
    assign `SC_DELAY sc_ref_line[69]=sc_ref_line[68];
    assign `SC_DELAY sc_ref_line[70]=sc_ref_line[69];
    assign `SC_DELAY sc_ref_line[71]=sc_ref_line[70];
    assign `SC_DELAY sc_ref_line[72]=sc_ref_line[71];
    assign `SC_DELAY sc_ref_line[73]=sc_ref_line[72];
    assign `SC_DELAY sc_ref_line[74]=sc_ref_line[73];
    assign `SC_DELAY sc_ref_line[75]=sc_ref_line[74];
    assign `SC_DELAY sc_ref_line[76]=sc_ref_line[75];
    assign `SC_DELAY sc_ref_line[77]=sc_ref_line[76];
    assign `SC_DELAY sc_ref_line[78]=sc_ref_line[77];
    assign `SC_DELAY sc_ref_line[79]=sc_ref_line[78];
    assign `SC_DELAY sc_ref_line[80]=sc_ref_line[79];
    assign `SC_DELAY sc_ref_line[81]=sc_ref_line[80];
    assign `SC_DELAY sc_ref_line[82]=sc_ref_line[81];
    assign `SC_DELAY sc_ref_line[83]=sc_ref_line[82];
    assign `SC_DELAY sc_ref_line[84]=sc_ref_line[83];
    assign `SC_DELAY sc_ref_line[85]=sc_ref_line[84];
    assign `SC_DELAY sc_ref_line[86]=sc_ref_line[85];
    assign `SC_DELAY sc_ref_line[87]=sc_ref_line[86];
    assign `SC_DELAY sc_ref_line[88]=sc_ref_line[87];
    assign `SC_DELAY sc_ref_line[89]=sc_ref_line[88];
    assign `SC_DELAY sc_ref_line[90]=sc_ref_line[89];
    assign `SC_DELAY sc_ref_line[91]=sc_ref_line[90];
    assign `SC_DELAY sc_ref_line[92]=sc_ref_line[91];
    assign `SC_DELAY sc_ref_line[93]=sc_ref_line[92];
    assign `SC_DELAY sc_ref_line[94]=sc_ref_line[93];
    assign `SC_DELAY sc_ref_line[95]=sc_ref_line[94];
    assign `SC_DELAY sc_ref_line[96]=sc_ref_line[95];
    assign `SC_DELAY sc_ref_line[97]=sc_ref_line[96];
    assign `SC_DELAY sc_ref_line[98]=sc_ref_line[97];
    assign `SC_DELAY sc_ref_line[99]=sc_ref_line[98];
    assign `SC_DELAY sc_ref_line[100]=sc_ref_line[99];
    assign `SC_DELAY sc_ref_line[101]=sc_ref_line[100];
    assign `SC_DELAY sc_ref_line[102]=sc_ref_line[101];
    assign `SC_DELAY sc_ref_line[103]=sc_ref_line[102];
    assign `SC_DELAY sc_ref_line[104]=sc_ref_line[103];
    assign `SC_DELAY sc_ref_line[105]=sc_ref_line[104];
    assign `SC_DELAY sc_ref_line[106]=sc_ref_line[105];
    assign `SC_DELAY sc_ref_line[107]=sc_ref_line[106];
    assign `SC_DELAY sc_ref_line[108]=sc_ref_line[107];
    assign `SC_DELAY sc_ref_line[109]=sc_ref_line[108];
    assign `SC_DELAY sc_ref_line[110]=sc_ref_line[109];
    assign `SC_DELAY sc_ref_line[111]=sc_ref_line[110];
    assign sc_mux_line[0]=selected[0] ? sc_tx_line[1] : sc_tx_line[0];
    assign sc_mux_line[1]=selected[0] ? sc_tx_line[3] : sc_tx_line[2];
    assign sc_mux_line[2]=selected[0] ? sc_tx_line[5] : sc_tx_line[4];
    assign sc_mux_line[3]=selected[0] ? sc_tx_line[7] : sc_tx_line[6];
    assign sc_mux_line[4]=selected[0] ? sc_tx_line[9] : sc_tx_line[8];
    assign sc_mux_line[5]=selected[0] ? sc_tx_line[11] : sc_tx_line[10];
    assign sc_mux_line[6]=selected[0] ? sc_tx_line[13] : sc_tx_line[12];
    assign sc_mux_line[7]=selected[0] ? sc_tx_line[15] : sc_tx_line[14];
    assign sc_mux_line[8]=selected[0] ? sc_tx_line[17] : sc_tx_line[16];
    assign sc_mux_line[9]=selected[0] ? sc_tx_line[19] : sc_tx_line[18];
    assign sc_mux_line[10]=selected[0] ? sc_tx_line[21] : sc_tx_line[20];
    assign sc_mux_line[11]=selected[0] ? sc_tx_line[23] : sc_tx_line[22];
    assign sc_mux_line[12]=selected[0] ? sc_tx_line[25] : sc_tx_line[24];
    assign sc_mux_line[13]=selected[0] ? sc_tx_line[27] : sc_tx_line[26];
    assign sc_mux_line[14]=selected[0] ? sc_tx_line[29] : sc_tx_line[28];
    assign sc_mux_line[15]=selected[0] ? sc_tx_line[31] : sc_tx_line[30];
    assign sc_mux_line[16]=selected[1] ? sc_mux_line[1] : sc_mux_line[0];
    assign sc_mux_line[17]=selected[1] ? sc_mux_line[3] : sc_mux_line[2];
    assign sc_mux_line[18]=selected[1] ? sc_mux_line[5] : sc_mux_line[4];
    assign sc_mux_line[19]=selected[1] ? sc_mux_line[7] : sc_mux_line[6];
    assign sc_mux_line[20]=selected[1] ? sc_mux_line[9] : sc_mux_line[8];
    assign sc_mux_line[21]=selected[1] ? sc_mux_line[11] : sc_mux_line[10];
    assign sc_mux_line[22]=selected[1] ? sc_mux_line[13] : sc_mux_line[12];
    assign sc_mux_line[23]=selected[1] ? sc_mux_line[15] : sc_mux_line[14];
    assign sc_mux_line[24]=selected[2] ? sc_mux_line[17] : sc_mux_line[16];
    assign sc_mux_line[25]=selected[2] ? sc_mux_line[19] : sc_mux_line[18];
    assign sc_mux_line[26]=selected[2] ? sc_mux_line[21] : sc_mux_line[20];
    assign sc_mux_line[27]=selected[2] ? sc_mux_line[23] : sc_mux_line[22];
    assign sc_mux_line[28]=selected[3] ? sc_mux_line[25] : sc_mux_line[24];
    assign sc_mux_line[29]=selected[3] ? sc_mux_line[27] : sc_mux_line[26];
    assign sc_mux_line[30]=selected[4] ? sc_mux_line[29] : sc_mux_line[28];
`undef SC_DELAY
`endif
`ifdef FORMAL
    always @* begin
        if(!cfg_subcycle_en) assert(pad==tx && pad_oe==oe);
        if(cfg_subcycle_en && !permit) assert(!pad_oe);
        if(cfg_subcycle_en && !active) assert(pad==send);
    end
`endif
endmodule
