"""HTTP integration against the real isolated OceanBase schema; disposable fixtures."""
from datetime import timedelta
import uuid
from fastapi.testclient import TestClient
from sqlalchemy import delete, select
from course_common import require_oceanbase,save,SessionLocal
from app.main import app
from app.models import User,Card,Bicycle,Terminal,Rental,Recharge,utc_now


def main():
    version=require_oceanbase();tag='BIZ-'+uuid.uuid4().hex[:10];cases=[]
    with TestClient(app) as c:
        auth=c.post('/api/auth/login',json={'username':'admin','password':'admin123'})
        auth.raise_for_status();headers={'Authorization':'Bearer '+auth.json()['token']}
        def request(label,method,path,expected,payload=None):
            r=c.request(method,'/api/'+path,headers=headers,json=payload)
            cases.append({'case':label,'method':method,'path':'/api/'+path,'expected':expected,'actual':r.status_code,'response':r.json()})
            assert r.status_code==expected,(label,r.text)
            return r.json()
        try:
            assert c.get('/api/cards').status_code==401
            u=request('实名用户创建','POST','users',200,{'username':tag,'full_name':'实验实名用户','phone':tag,'password':'demo12345'})
            request('唯一用户名冲突','POST','users',409,{'username':tag,'full_name':'重复用户','phone':tag+'x','password':'demo12345'})
            card=request('同一用户第一张卡','POST','cards',200,{'card_no':tag+'-1','user_id':u['id'],'balance':0})
            other=request('同一用户第二张卡','POST','cards',200,{'card_no':tag+'-2','user_id':u['id'],'balance':20})
            b=request('车辆一','POST','bicycles',200,{'bike_no':tag+'-1','location':'实验站','model':'测试'})
            b2=request('车辆二','POST','bicycles',200,{'bike_no':tag+'-2','location':'实验站','model':'测试'})
            term=request('充值终端创建','POST','terminals',200,{'terminal_no':tag,'name':'实验终端','location':'实验站'})
            rent={'card_id':card['id'],'bicycle_id':b['id']}
            request('零余额拒绝租车','POST','rentals/rent',400,rent)
            request('拒绝零元充值','POST','recharges',422,{'card_id':card['id'],'terminal_id':term['id'],'amount':0})
            recharge=request('充值与流水','POST','recharges',200,{'card_id':card['id'],'terminal_id':term['id'],'amount':20})
            assert recharge['balance_after']=='20.00'
            rental=request('租车成功','POST','rentals/rent',200,rent)
            request('同一卡禁止同时租第二辆','POST','rentals/rent',409,{'card_id':card['id'],'bicycle_id':b2['id']})
            request('同一车禁止再次租出','POST','rentals/rent',409,{'card_id':other['id'],'bicycle_id':b['id']})
            with SessionLocal.begin() as s:
                s.get(Rental,rental['id']).rented_at=utc_now()-timedelta(minutes=60,seconds=10)
            returned=request('模拟61分钟归还自动扣费','POST',f"rentals/{rental['id']}/return",200)
            assert returned['amount']=='2.00'
            request('拒绝重复归还','POST',f"rentals/{rental['id']}/return",409)
            with SessionLocal() as s:
                assert str(s.get(Card,card['id']).balance)=='18.00'
                assert s.get(Bicycle,b['id']).status=='available'
            request('历史流水保护禁止删除卡','DELETE',f"cards/{card['id']}",409)
            request('挂失','PUT',f"cards/{card['id']}",200,{'status':'blocked'})
            request('挂失后禁止租车','POST','rentals/rent',400,rent)
            request('挂失后禁止充值','POST','recharges',400,{'card_id':card['id'],'terminal_id':term['id'],'amount':20})
            request('车辆维护','PUT',f"bicycles/{b['id']}",200,{'status':'maintenance'})
            request('维护中不可租','POST','rentals/rent',409,{'card_id':other['id'],'bicycle_id':b['id']})
            save('business',{'version':version,'cases':cases,'balance_after_61_minutes':'18.00',
                            'time_manipulation':'Test fixture rented_at moved 60m10s into past, rounded to 61min; fee=2.00; not a 61-minute wall-clock test.'})
        finally:
            with SessionLocal.begin() as s:
                users=list(s.scalars(select(User.id).where(User.username==tag)))
                if users:
                    cards=list(s.scalars(select(Card.id).where(Card.user_id.in_(users))))
                    if cards:
                        s.execute(delete(Rental).where(Rental.card_id.in_(cards)))
                        s.execute(delete(Recharge).where(Recharge.card_id.in_(cards)))
                        s.execute(delete(Card).where(Card.id.in_(cards)))
                    s.execute(delete(User).where(User.id.in_(users)))
                s.execute(delete(Bicycle).where(Bicycle.bike_no.in_([tag+'-1',tag+'-2'])))
                s.execute(delete(Terminal).where(Terminal.terminal_no==tag))
if __name__=='__main__':main()
