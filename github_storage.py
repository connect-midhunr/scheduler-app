"""GitHub Contents API storage, with optimistic concurrency and no token logging."""
import base64
import json
from urllib.parse import quote, urlencode
from urllib.request import Request, urlopen
from urllib.error import HTTPError

class StorageConflict(Exception):
    pass

class GitHubPlanStore:
    def __init__(self, token, repository, branch='main', path='data/personal_plan.json'):
        self.url='https://api.github.com/repos/'+repository+'/contents/'+quote(path,safe='/')
        self.branch=branch
        self.headers={'Authorization':'Bearer '+token,'Accept':'application/vnd.github+json',
                      'X-GitHub-Api-Version':'2022-11-28','User-Agent':'IFFK-Planner'}

    def request(self, method, url, payload=None):
        data=None if payload is None else json.dumps(payload).encode('utf-8')
        headers=dict(self.headers)
        if data is not None: headers['Content-Type']='application/json'
        with urlopen(Request(url,data=data,headers=headers,method=method),timeout=15) as response:
            return json.load(response)

    def load(self):
        result=self.request('GET', self.url+'?'+urlencode({'ref':self.branch}))
        plan=json.loads(base64.b64decode(result['content']).decode('utf-8'))
        if not isinstance(plan,dict) or not isinstance(plan.get('watchlist'),dict) or not isinstance(plan.get('schedule'),list) or not isinstance(plan.get('watched'),list):
            raise ValueError('Invalid saved plan')
        return plan,result['sha']

    def save(self, plan, sha):
        payload={'message':'Save personal festival plan','branch':self.branch,'sha':sha,
                 'content':base64.b64encode((json.dumps(plan,ensure_ascii=False,indent=2)+'\n').encode('utf-8')).decode('ascii')}
        try:
            result=self.request('PUT',self.url,payload)
        except HTTPError as exc:
            if exc.code in (409,422): raise StorageConflict('Remote plan changed or write rejected') from None
            raise
        return result['content']['sha']
