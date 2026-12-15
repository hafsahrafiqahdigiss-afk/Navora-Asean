import urllib.request, gzip
url='https://hzuyoaxyyzyawmolookw.supabase.co/storage/v1/object/public/journal/nv-wide3/c0b043a6/app.js.gz'
open('app.js','wb').write(gzip.decompress(urllib.request.urlopen(url).read()))
print('app.js ok')
