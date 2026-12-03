from pathlib import Path
from datetime import datetime
from conftest import register
from app.core import Session, STORAGE
from app.models import User, Pet, Growth, Memory, Photo, MemorialPage, Work, WorkMedia, Challenge, ChallengeEntry, Event, EventAward, Marathon, MarathonParticipant, MarathonCompletion


def _pet(client,email='memorial-owner@example.com'):
    register(client,email)
    response=client.post('/api/pets',json={'name':'小满','species':'cat','color':'橘白','birthday':'2021-05-01','personality':'温柔'})
    assert response.status_code==201,response.text
    return response.json()['id']


def test_memorial_page_snapshots_real_records_and_defaults_private(client):
    pet_id=_pet(client)
    with Session() as db:
        pet=db.get(Pet,pet_id)
        db.add(Growth(pet_id=pet_id,title='第一次出游',content='和家人去了公园'))
        db.add(Memory(pet_id=pet_id,title='最爱的玩具',content='蓝色小球'))
        photo_path='pets/memorial-test.png'
        target=STORAGE/photo_path
        target.parent.mkdir(parents=True,exist_ok=True)
        target.write_bytes(b'not-a-real-image-but-test-copy-bytes')
        db.add(Photo(pet_id=pet_id,path=photo_path))
        db.commit()

    created=client.post(f'/api/pets/{pet_id}/memorial',json={})
    assert created.status_code==201,created.text
    page=created.json()
    assert page['visibility']=='private'
    assert page['share_token'] and page['share_url']
    titles=[x['title'] for x in page['timeline']]
    assert '第一次出游' in titles and '最爱的玩具' in titles
    photo=next(x for x in page['timeline'] if x['type']=='photo')
    assert photo['asset_url']
    assert (STORAGE/'memorials'/page['id']/photo['asset']).is_file()
    assert client.get(f"/api/memorials/{page['id']}").status_code==404
    assert client.get(page['share_url'].replace('/memorials','/api/memorials')).status_code==404


def test_memorial_visibility_owner_edit_and_visitor_interactions(client):
    pet_id=_pet(client)
    created=client.post(f'/api/pets/{pet_id}/memorial',json={})
    page=created.json();page_id=page['id']
    assert client.patch(f'/api/memorial-pages/{page_id}',json={'memorial_text':'谢谢你陪伴我的每一天。','visibility':'link'}).status_code==200
    shared=client.get('/api'+page['share_url'])
    assert shared.status_code==200,shared.text
    assert 'share_token' not in shared.json()
    assert shared.json()['memorial_text']=='谢谢你陪伴我的每一天。'

    visitor=client.__class__(client.app)
    device={'x-device-id':'visitor-device-0001'}
    flower=visitor.post(f'/api/memorials/{page_id}/interactions/flower?token={page["share_token"]}',headers=device)
    assert flower.status_code==201,flower.text
    duplicate=visitor.post(f'/api/memorials/{page_id}/interactions/flower?token={page["share_token"]}',headers=device)
    assert duplicate.status_code==409
    light=visitor.post(f'/api/memorials/{page_id}/interactions/light?token={page["share_token"]}',headers=device)
    assert light.status_code==201,light.text
    assert light.json()['flowers']==1 and light.json()['lights']==1

    assert client.patch(f'/api/memorial-pages/{page_id}',json={'visibility':'public'}).status_code==200
    public=visitor.get(f'/api/memorials/{page_id}')
    assert public.status_code==200
    anonymous=client.__class__(client.app)
    assert anonymous.patch(f'/api/memorial-pages/{page_id}',json={'memorial_text':'匿名访客不能改'}).status_code==404
    other=client.__class__(client.app)
    register(other,'memorial-outsider@example.com')
    assert other.patch(f'/api/memorial-pages/{page_id}',json={'memorial_text':'其他用户不能改'}).status_code==404


def test_pet_delete_requires_confirmation_and_preserves_memorial_snapshot(client):
    pet_id=_pet(client)
    with Session() as db:
        db.add(Memory(pet_id=pet_id,title='珍贵回忆',content='一起看过日落'))
        db.commit()
    page=client.post(f'/api/pets/{pet_id}/memorial',json={}).json()
    client.patch('/api/memorial-pages/'+page['id'],json={'visibility':'link'})
    blocked=client.delete(f'/api/pets/{pet_id}')
    assert blocked.status_code==409,blocked.text
    deleted=client.delete(f'/api/pets/{pet_id}?preserve_memorial=true')
    assert deleted.status_code==200,deleted.text
    assert client.get(f'/api/pets/{pet_id}').status_code==404
    owner_view=client.get('/api/memorial-pages/'+page['id'])
    assert owner_view.status_code==200,owner_view.text
    preserved=client.get(f'/api/memorials/share/{page["share_token"]}')
    assert preserved.status_code==200,preserved.text
    assert preserved.json()['preserved_after_pet_delete'] is True
    assert any(x['title']=='珍贵回忆' for x in preserved.json()['timeline'])
    with Session() as db:
        stored=db.get(MemorialPage,page['id'])
        assert stored.pet_id is None and stored.owner_user_id is not None


def test_memorial_timeline_includes_verified_marathon_completion_and_published_pageant_honor(client):
    pet_id=_pet(client,'memorial-timeline-owner@example.com')
    with Session() as db:
        pet=db.get(Pet,pet_id)
        owner=db.query(User).filter_by(email='memorial-timeline-owner@example.com').one()
        work=Work(pet_id=pet_id,title='海边写真')
        db.add(work);db.flush()
        db.add(WorkMedia(work_id=work.id,path='timeline-pageant.png'))
        challenge=Challenge(kind='pageant',title='春日线上选美',description='',rules='',
            starts_at='2026-01-01T00:00:00+00:00',ends_at='2026-01-08T00:00:00+00:00',
            status='closed',created_by=owner.id)
        db.add(challenge);db.flush()
        pageant_event=Event(legacy_challenge_id=challenge.id,title=challenge.title,description='',
            status='results_published',starts_at=datetime(2026,1,1),ends_at=datetime(2026,1,8),created_by=owner.id)
        db.add(pageant_event);db.flush()
        entry=ChallengeEntry(challenge_id=challenge.id,user_id=owner.id,pet_id=pet_id,work_id=work.id,caption='真实参赛作品',award_label='春日人气萌宠')
        db.add(entry);db.flush()
        award=EventAward(event_id=pageant_event.id,challenge_entry_id=entry.id,label='春日人气萌宠',awarded_by=owner.id)
        db.add(award)
        marathon_event=Event(title='七日陪伴马拉松',description='',status='ended',
            starts_at=datetime(2026,2,1),ends_at=datetime(2026,2,8),created_by=owner.id)
        db.add(marathon_event);db.flush()
        marathon=Marathon(event_id=marathon_event.id,title='七日陪伴马拉松',description='真实线上累计活动',
            target_km=5,starts_at=datetime(2026,2,1),ends_at=datetime(2026,2,8),created_by=owner.id)
        db.add(marathon);db.flush()
        participant=MarathonParticipant(marathon_id=marathon.id,user_id=owner.id,pet_id=pet_id,status='completed')
        db.add(participant);db.flush()
        completion=MarathonCompletion(participant_id=participant.id,certificate_code='PV-MEMORIAL-2026-001',
            completed_km=5,completed_m=5000)
        db.add(completion);db.commit()
        expected_award_id=award.id
        expected_completion_id=completion.id

    created=client.post(f'/api/pets/{pet_id}/memorial',json={})
    assert created.status_code==201,created.text
    timeline=created.json()['timeline']
    honor=next(item for item in timeline if item['type']=='honor')
    finish=next(item for item in timeline if item['type']=='marathon')
    assert honor['title']=='春日人气萌宠'
    assert honor['content']=='春日线上选美'
    assert finish['title']=='线上马拉松完赛'
    assert finish['content']=='七日陪伴马拉松 · 累计 5 km'
    with Session() as db:
        assert db.get(EventAward,expected_award_id).label==honor['title']
        assert db.get(MarathonCompletion,expected_completion_id).completed_km==5
