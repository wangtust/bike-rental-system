from algorithms.serializability.serializability import analyze

def test_serializable():
    result = analyze([('T1','R','A'),('T1','W','A'),('T2','R','A')])
    assert result['serializable'] and result['serial_order'] == ['T1','T2']

def test_cycle():
    r = analyze([('T1','W','A'),('T2','R','A'),('T2','W','B'),('T1','R','B')])
    assert not r['serializable'] and r['serial_order'] is None

def test_read_read_not_conflict():
    assert analyze([('T1','R','X'),('T2','R','X')])['serializable']
