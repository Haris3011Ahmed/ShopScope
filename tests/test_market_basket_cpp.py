import shutil
import subprocess
from pathlib import Path
import pytest

ROOT = Path(__file__).resolve().parents[1]

@pytest.mark.skipif(not shutil.which('g++'), reason='g++ is not installed')
def test_cpp_engine_counts_product_pairs(tmp_path):
    binary = tmp_path / 'market_basket'
    source = ROOT / 'app' / 'cpp' / 'market_basket.cpp'
    subprocess.run(['g++', '-std=c++17', '-O2', str(source), '-o', str(binary)], check=True)
    data = '1\t1\tBread\n1\t2\tButter\n2\t1\tBread\n2\t2\tButter\n3\t1\tBread\n'
    result = subprocess.run([str(binary)], input=data, text=True, capture_output=True, check=True)
    assert '1\t2\t2\t3\t2\t3' in result.stdout
