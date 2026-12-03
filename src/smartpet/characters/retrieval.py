"""Deterministic Chinese-aware lexical retrieval. Evaluation files never load."""
import json
import re

COMMON={'小白','小鸡毛','小金毛','maltese','retriever','你','我','的','吗','我们','你们'}


def terms(text):
    text=str(text).lower()
    for word in sorted(COMMON,key=len,reverse=True):text=text.replace(word,' ')
    tokens=set(re.findall(r'[a-z0-9_]{2,}',text))
    for group in re.findall(r'[\u4e00-\u9fff]+',text):tokens.update(group[i:i+2] for i in range(len(group)-1))
    return tokens


def score(query,text):return len(terms(query)&terms(text))


class LorebookRetriever:
    def __init__(self,manager):self.manager=manager

    def retrieve(self,query,limit=4,budget=650):
        ranked=[]
        for r in self.manager.lore:
            if r.get('always_include'):continue
            keys=[k for k in r.get('keys',[]) if k.lower() not in COMMON]
            s=score(query,' '.join(keys))+sum(3 for k in keys if len(k)>1 and k.lower() in query.lower())
            if s:ranked.append((-s,r['id'],r))
        result=[];used=0
        for _,_,r in sorted(ranked):
            item={k:r.get(k) for k in ('id','scope','content','source_ids')}
            length=len(json.dumps(item,ensure_ascii=False))
            if used+length<=budget:result.append(item);used+=length
            if len(result)>=limit:break
        return result


class FewShotRetriever:
    def __init__(self,manager):self.manager=manager

    def retrieve(self,character,query,limit=2,budget=950):
        rows=[]
        for r in self.manager.dialogues:
            if r.get('character_id')!=character:continue
            messages=r.get('messages',[])
            user=' '.join(m['content'] for m in messages if m.get('role')=='user')
            # Buying a toy and asking its price share a noun but imply very
            # different facts. Do not leak a gift/inventory example into a quote.
            if re.search(r'多少钱|价格|值多少|how much|price',query,re.I) and not re.search(r'多少钱|价格|值多少|how much|price',user,re.I):continue
            s=score(query,user)
            if s:rows.append((-s,r['id'],r))
        result=[];used=0
        for _,_,r in sorted(rows):
            item=dict(id=r['id'],messages=r['messages'],policy='illustrative_only')
            size=len(json.dumps(item,ensure_ascii=False))
            if used+size<=budget:result.append(item);used+=size
            if len(result)>=limit:break
        return result
