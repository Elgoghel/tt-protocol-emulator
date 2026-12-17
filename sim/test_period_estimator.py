from random import Random
from model.period_estimator import PeriodEstimator
from sim.bench import ROOT,bench


def vectors(path,n=64):
    rng=Random(602)
    periods=[6,6250,7,8,11,60,120,520]+rng.sample(range(12,6250),n-8)
    passed=0
    with path.open('w') as f:
        g=PeriodEstimator()

        def hold(x,length,clear=False):
            # A constant run can change outputs only on two sample qualification
            # or saturation. Emit runs with a starting age checked on EVERY clock.
            while length:
                g.step(x,clear)
                count=1 if clear or x!=g.level else min(length,max(1,65536-g.age))
                if g.timeout and x==g.level:
                    count=length
                print(int(clear),x,count,f'{g.status():x}',g.age,file=f)
                g.age=min(65535,g.age+count-1)
                length-=count
                clear=False

        for i,p in enumerate(periods):
            idle=rng.randrange(2)
            hold(idle,1,True)
            hold(idle,p*rng.randint(2,5))
            for byte in [rng.randrange(256),[0,255,0xaa,0x55][i%4],rng.randrange(256)]:
                for b in [0]+[(byte>>j)&1 for j in range(8)]+[1]:
                    hold(b^1^idle,p)
                hold(idle,p*rng.randrange(1,4))
            # A long inter-frame gap and isolated one-clock disturbance.
            hold(idle,5*p)
            hold(1-idle,1)
            hold(idle,3*p-1)
            for k in [1,1,1,2,3,1,1,1,2,1,1,1]:
                hold(1-g.level,p*k)
            assert g.idle==idle and not g.warning, (p,g.status())
            passed+=g.locked and abs(g.period-p)<=1
        assert passed/n>=.98
        print(f'rates={n} range=6..6250 lock={passed}/{n} idle={n}/{n}')
        for pattern in ([1]*24,[2,4]*12,[1]*8+[2,4,6]*6):
            hold(1,1,True)
            for k in pattern:
                hold(1-g.level,17*k)
            assert g.locked and g.warning
        print('ambiguity: alternating, 2/4 UI and even-only longer runs PASS')
        hold(1,1,True)
        for d in [17,17,18,16,33,35,51,17,17]:
            hold(1-g.level,d)
        assert g.locked and g.period==17
        hold(g.level,65540)
        assert g.timeout and g.overrun and not g.locked and g.age==65535


def host(path):
    from sim.test_4lane_concurrent import Pins
    with path.open('w') as f:
        p=Pins(f)
        for sel,pad in enumerate((0,1,2,5)):
            t=9+sel
            for _ in range(4):
                p.tick(0,1<<pad)
            p.tick(240+sel,192|1<<pad)
            for _ in range(4*t):
                p.tick(0,1<<pad)
            for j in range(t*20):
                p.tick(0,(j//t%2)<<pad)
            for c,v in [(248,t),(249,0),(250,28)]:
                p.tick(c,192|1<<pad,0xff0000,v<<16)
            p.send([(1,244)])


def test_period(tmp_path):
    vectors(tmp_path/'period.txt')
    bench(tmp_path,'tb_period')
    host(tmp_path/'pins.hex')
    bench(tmp_path,'tb_pins')


if __name__=='__main__':
    d=ROOT/'build/period'
    d.mkdir(parents=True,exist_ok=True)
    test_period(d)
