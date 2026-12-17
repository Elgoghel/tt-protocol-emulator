"""Binary Mealy transition cover and pairwise characterizing suffixes."""
from collections import deque
from itertools import product
from .ltimed_xray import access


def distinguish(m,q,r):
    todo=deque([(q,r,'')])
    seen=set()
    while todo:
        a,b,path=todo.popleft()
        if (a,b) in seen:
            continue
        seen.add((a,b))
        for bit in (0,1):
            x,y=m[a][bit]
            u,v=m[b][bit]
            if y!=v:
                return path+str(bit)
            todo.append((x,u,path+str(bit)))
    raise ValueError('equivalent states in hypothesis')


def suite(machine,extra_states=0,coverage=0):
    paths=access(machine)
    suffixes={distinguish(machine,i,j) for i in paths for j in paths if i<j} or {''}
    seen=set()
    for i in sorted(paths,key=lambda q: (coverage>>q&1,len(paths[q]),q)):
        for tail in ('','0','1'):
            for n in range(extra_states+1):
                for part in product('01',repeat=n):
                    for suffix in sorted(suffixes):
                        s=paths[i]+tail+''.join(part)+suffix
                        if s and s not in seen:
                            seen.add(s)
                            yield s
