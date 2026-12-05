from datetime import datetime

def overlaps(a,b):
    return datetime.fromisoformat(a['start']) < datetime.fromisoformat(b['end']) and datetime.fromisoformat(b['start']) < datetime.fromisoformat(a['end'])

def add_screening(state, screening, by_id):
    old=list(state['schedule'])
    removed=[i for i in old if i != screening['id'] and overlaps(by_id[i],screening)]
    state['schedule']=[i for i in old if i not in removed and i!=screening['id']]+[screening['id']]
    state['watchlist'].setdefault(screening['film_id'], 'Medium')
    return removed
