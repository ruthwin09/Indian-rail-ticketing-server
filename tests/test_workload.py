import pytest

from simulator.exceptions import InvalidConfigurationError
from simulator.workload import WorkloadConfig, generate_workload


def test_workload_reproducible_and_modes():
    cfg_peak = WorkloadConfig(mode="peak_tatkal", num_requests=500, seed=123)
    res1 = generate_workload(cfg_peak)
    res2 = generate_workload(cfg_peak)

    assert len(res1["requests"]) == 500
    assert [r.virtual_address for r in res1["requests"]] == [
        r.virtual_address for r in res2["requests"]
    ]

    cfg_norm = WorkloadConfig(mode="normal", num_requests=500, seed=123)
    res_norm = generate_workload(cfg_norm)
    assert res1["summary"]["write_count"] > res_norm["summary"]["write_count"]


def test_workload_invalid_config_raises():
    with pytest.raises(InvalidConfigurationError):
        generate_workload(WorkloadConfig(num_requests=0))
    with pytest.raises(InvalidConfigurationError):
        generate_workload(WorkloadConfig(locality=1.5))
    with pytest.raises(InvalidConfigurationError):
        generate_workload(WorkloadConfig(num_cores=32))
