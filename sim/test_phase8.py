from verification import continuous_spi, switch_equivalence, switch_holdout
import pytest


def test_recovered_switch():
    switch_equivalence.check()


def test_late_counterexample(tmp_path):
    v = tmp_path/"broken.v"
    v.write_text(switch_equivalence.HDL.read_text().replace("5'd27: begin state <= 4'd10; reply <= 1'b1",
                                                         "5'd27: begin state <= 4'd10; reply <= 1'b0"))
    with pytest.raises(AssertionError, match="1011011101"):
        switch_equivalence.check(v)


def test_unlocked_holdout():
    switch_holdout.check()


def test_continuous_spi():
    continuous_spi.check()
