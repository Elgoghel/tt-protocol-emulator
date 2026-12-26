# make            bitstream with the open flow (about 5 minutes)
# make CLK_DIV=2  13.5 MHz variant, for a glitch a 24 MS/s analyzer always sees
# make flash      load into SRAM (lost on power-off)
# make flash-keep write the configuration flash
# make vendor     Gowin EDA, needs gw_sh on PATH
BOARD   ?= tangnano20k
CLK_DIV ?= 1
SEED    ?= 1
BAUD    ?= 115200
ifneq ($(BOARD),tangnano20k)
$(error Only tangnano20k has pins and a build. Got $(BOARD))
endif
ROOT := ../../..
V2   := $(addprefix $(ROOT)/src/,rtl/tt_um_transducer_top.v tt_lane.v tt_codec.v tt_live.v tt_period_estimator.v)
SRC  := sram_gw2a.v uart.v bridge.v bench_core.v tangnano20k.v
OUT  := build/$(BOARD)-div$(CLK_DIV)$(if $(filter-out 115200,$(BAUD)),-$(BAUD))
PART := GW2AR-LV18QN88C8/I7
MHZ  := $(if $(filter 2,$(CLK_DIV)),13.5,27)

$(OUT).fs: $(OUT).pnr.json
	gowin_pack -d GW2A-18C -o $@ $<
	sha256sum $@ | tee $@.sha256

$(OUT).pnr.json: $(OUT).json tangnano20k.cst
	nextpnr-himbaechel --json $< --write $@ --device $(PART) --vopt family=GW2A-18C \
	    --vopt cst=tangnano20k.cst --freq $(MHZ) --seed $(SEED) \
	    --report $(OUT).report.json > $(OUT).pnr.log 2>&1 || { tail -20 $(OUT).pnr.log; exit 1; }
	python3 check_build.py $(OUT).report.json $(OUT).pnr.log $(MHZ)

$(OUT).json: $(V2) $(SRC) | frozen
	mkdir -p build
	yosys -q -l $(OUT).yosys.log -p "read_verilog -sv $(V2) $(SRC); \
	    chparam -set CLK_DIV $(CLK_DIV) -set BAUD $(BAUD) tangnano20k; \
	    synth_gowin -top tangnano20k -family gw2a -json $@"

# The chip sources must be the frozen commit, byte for byte.
frozen:
	git -C $(ROOT) diff --exit-code --stat 60198ea -- src

netlist: $(OUT).json
	yosys -q -p "read_json $<; write_verilog -noattr $(OUT).netlist.v"

flash: $(OUT).fs
	openFPGALoader -b $(BOARD) $<
flash-keep: $(OUT).fs
	openFPGALoader -b $(BOARD) -f $<
vendor: frozen
	gw_sh gowin.tcl $(CLK_DIV)
clean:
	rm -rf build impl
.PHONY: frozen flash flash-keep vendor clean netlist
.SECONDARY:
