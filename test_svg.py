import re
s = open('test_vtracer.svg').read()
paths = re.findall(r'<path d=\"(.*?)\" fill=\"(.*?)\"', s)
print([p[1] for p in paths])
