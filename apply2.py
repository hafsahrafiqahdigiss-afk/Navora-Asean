import urllib.request, gzip
BASE='https://hzuyoaxyyzyawmolookw.supabase.co/storage/v1/object/public/journal/nv-wide2/'
for n in ['index.html','app.js','styles.css']:
    data=urllib.request.urlopen(BASE+n+'.gz').read()
    open(n,'wb').write(gzip.decompress(data))
    print(n,'ok')
