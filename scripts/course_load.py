import time
from course_common import require_oceanbase, save, engine, text
from generate_data import generate
version=require_oceanbase()
with engine.connect() as c: present=c.scalar(text("SELECT COUNT(*) FROM users WHERE username LIKE 'perfuser%'"))
begin=time.perf_counter()
if present==0: generate(100000)
elif present!=100000: raise RuntimeError('Incomplete previous generation; inspect data before retrying')
with engine.connect() as c:
    counts={t:c.scalar(text(f'SELECT COUNT(*) FROM `{t}`')) for t in
        ['users','rfid_cards','bicycles','recharge_terminals','rental_records','recharge_records']}
with engine.connect() as c:
    checks={name:c.scalar(text(sql)) for name,sql in {
        'cards_missing_users':'SELECT COUNT(*) FROM rfid_cards c LEFT JOIN users u ON u.id=c.user_id WHERE u.id IS NULL',
        'rentals_missing_cards':'SELECT COUNT(*) FROM rental_records r LEFT JOIN rfid_cards c ON c.id=r.card_id WHERE c.id IS NULL',
        'rentals_missing_bikes':'SELECT COUNT(*) FROM rental_records r LEFT JOIN bicycles b ON b.id=r.bicycle_id WHERE b.id IS NULL',
        'recharges_missing_cards':'SELECT COUNT(*) FROM recharge_records r LEFT JOIN rfid_cards c ON c.id=r.card_id WHERE c.id IS NULL',
        'recharges_missing_terminals':'SELECT COUNT(*) FROM recharge_records r LEFT JOIN recharge_terminals t ON t.id=r.terminal_id WHERE t.id IS NULL',
        'negative_card_balances':'SELECT COUNT(*) FROM rfid_cards WHERE balance<0',
        'invalid_rental_intervals':'SELECT COUNT(*) FROM rental_records WHERE returned_at<rented_at',
        'invalid_recharge_arithmetic':'SELECT COUNT(*) FROM recharge_records WHERE balance_after<>balance_before+amount'
    }.items()}
assert all(v==0 for v in checks.values()),checks
assert min(counts.values())>=100000
save('load',{'version':version,'new_rows_per_table':100000,'counts':counts,
    'elapsed_seconds':time.perf_counter()-begin,'generated_this_run':present==0,
    'integrity_checks':checks,'batch_size':1000,'method':'SQLAlchemy bulk INSERT; committed once per 1000-row batch; six related tables; synthetic data'})
