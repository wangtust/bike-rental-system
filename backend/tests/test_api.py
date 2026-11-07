"""End-to-end HTTP tests using SQLite preview. OceanBase integration requires external DB."""
import os
import tempfile
from pathlib import Path

DB_FILE = Path(tempfile.gettempdir()) / f'bike_rental_test_{os.getpid()}.db'
DB_FILE.unlink(missing_ok=True)
os.environ['DATABASE_URL'] = f'sqlite:///{DB_FILE}'
os.environ['JWT_SECRET'] = 'random-key-for-course-test-only-2026'
from fastapi.testclient import TestClient
from app.main import app


def test_rent_recharge_and_return():
    with TestClient(app) as client:
        noauth = client.get('/api/cards')
        assert noauth.status_code == 401
        login = client.post('/api/auth/login', json={'username':'admin','password':'admin123'})
        assert login.status_code == 200,login.text
        token = login.json()['token']
        headers = {'Authorization':'Bearer '+token}
        health = client.get('/api/health').json()
        assert 'SQLite' in health['database']
        created_user = client.post('/api/users',json={'username':'testuser','full_name':'测试用户',
                            'phone':'13899999999','password':'abcdefg'},headers=headers)
        assert created_user.status_code == 200,created_user.text
        user_id=created_user.json()['id']
        card=client.post('/api/cards',json={'card_no':'RFID-TEST-01','user_id':user_id,'balance':0},headers=headers)
        assert card.status_code==200,card.text
        card_id=card.json()['id']
        bike=client.post('/api/bicycles',json={'bike_no':'BIKE-TEST-01','model':'测试车','location':'测试站'},headers=headers)
        assert bike.status_code==200,bike.text
        bike_id=bike.json()['id']
        terminals=client.get('/api/terminals',headers=headers).json()
        recharged=client.post('/api/recharges',json={'card_id':card_id,'terminal_id':terminals[0]['id'],'amount':50},headers=headers)
        assert recharged.status_code==200,recharged.text
        assert recharged.json()['balance_after']=='50.00'
        rental=client.post('/api/rentals/rent',json={'card_id':card_id,'bicycle_id':bike_id},headers=headers)
        assert rental.status_code==200,rental.text
        rid=rental.json()['id']
        duplicate=client.post('/api/rentals/rent',json={'card_id':card_id,'bicycle_id':bike_id},headers=headers)
        assert duplicate.status_code == 409
        returned=client.post(f'/api/rentals/{rid}/return',headers=headers)
        assert returned.status_code == 200,returned.text
        assert returned.json()['status']=='finished'
        assert client.post(f'/api/rentals/{rid}/return',headers=headers).status_code == 409
        assert client.delete(f'/api/cards/{card_id}',headers=headers).status_code == 409
        stats=client.get('/api/stats',headers=headers)
        assert stats.status_code == 200 and stats.json()['rentals'] > 0
        index=client.post('/api/experiments/index',headers=headers)
        assert index.status_code==200,index.text
        assert len(index.json()['results'])==2
        print('API tests: login, auth, CRUD, recharge, rent/return, conflicts, stats, index OK')
