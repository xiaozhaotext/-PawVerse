from .deps import *
from ..models import Event, EventAward, ChallengeEntry, Work


@router.get('/pets/{pet_id}/honors')
def pet_honors(pet_id:str,user:User=Depends(current_user),db:Session=Depends(db_session)):
    pet_owned(db,pet_id,user)
    rows=db.query(EventAward,Event,ChallengeEntry,Work).join(Event,EventAward.event_id==Event.id).join(ChallengeEntry,EventAward.challenge_entry_id==ChallengeEntry.id).join(Work,ChallengeEntry.work_id==Work.id).filter(ChallengeEntry.pet_id==pet_id,Event.status=='results_published').order_by(EventAward.created_at.desc()).all()
    return [{'id':award.id,'label':award.label,'event_title':event.title,'work_title':work.title,'created_at':award.created_at} for award,event,entry,work in rows]
