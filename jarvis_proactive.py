import datetime as dt
import json
import re
import time
import shutil

class Proactive:
    def __init__(self, path):
        self.path = path
        self.data = {'schedules': []}
        if path.exists():
            self.data = json.loads(path.read_text(encoding='utf-8'))
        self.enabled = False
        self.last = 0
        self.alerts = {}
        self.high = {}

    def save(self):
        tmp = self.path.with_suffix('.tmp')
        tmp.write_text(json.dumps(self.data, indent=2), encoding='utf-8')
        tmp.replace(self.path)

    def command(self, command, clean, speak):
        if command in ('enable proactive mode', 'monitor my system', 'disable proactive mode'):
            self.enabled = command != 'disable proactive mode'
            self.high.clear()
            speak('Proactive mode ' + ('enabled.' if self.enabled else 'disabled.'))
        elif command == 'show scheduled activities':
            speak('\n'.join(f"{i}. {s['name']} at {s['time']}" for i,s in enumerate(self.data['schedules'],1)) or 'No scheduled activities.')
        elif m := re.fullmatch(r'cancel schedule (\d+)', command):
            i = int(m[1])-1
            if 0 <= i < len(self.data['schedules']):
                self.data['schedules'].pop(i); self.save(); speak('Schedule cancelled.')
            else: speak('Schedule not found.')
        elif m := re.fullmatch(r'(?:give me my morning briefing at|open (.+) every day at)\s+(\d{1,2})(?::(\d{2}))?\s*(am|pm)?', command):
            name = m[1] or 'daily briefing'
            hour, minute = int(m[2]), int(m[3] or 0)
            if m[4]:
                if not 1 <= hour <= 12: speak('Invalid hour.'); return True
                hour = hour % 12 + (12 if m[4]=='pm' else 0)
            if hour > 23 or minute > 59: speak('Invalid time.'); return True
            if name not in ('daily briefing','solidworks','notepad','calculator','paint','visual studio code'):
                speak('That application is not supported for scheduling.'); return True
            self.data['schedules'].append({'name':name,'time':f'{hour:02}:{minute:02}','last':''}); self.save()
            speak('Daily schedule saved. Enable proactive mode to run it.')
        else: return False
        return True

    def tick(self, psutil, speak, launch, tasks):
        if not self.enabled: return
        now = dt.datetime.now()
        for s in self.data['schedules']:
            day = now.date().isoformat()
            if s['time'] == now.strftime('%H:%M') and s['last'] != day:
                s['last'] = day; self.save()
                if s['name']=='daily briefing': speak(now.strftime('Good morning. Today is %A, %d %B.') + ' Pending tasks: ' + (tasks() or 'None.'))
                else: launch(s['name'])
        t = time.monotonic()
        if t-self.last < 10: return
        self.last = t
        def alert(key, condition, message, delay=0):
            if not condition: self.high.pop(key,None); return
            start = self.high.setdefault(key,t)
            if t-start >= delay and (key not in self.alerts or t-self.alerts[key]>=900):
                self.alerts[key]=t; speak(message)
        if psutil:
            b=psutil.sensors_battery()
            alert('battery', bool(b and not b.power_plugged and b.percent<20), 'Battery below 20 percent.')
            alert('cpu', psutil.cpu_percent(interval=None)>90, 'CPU usage has remained high.',60)
            alert('ram', psutil.virtual_memory().percent>85, 'RAM usage has remained above 85 percent.',60)
        alert('disk', shutil.disk_usage(self.path.parent).free < 5*1024**3, 'Less than five gigabytes of storage remain on the data drive.')
