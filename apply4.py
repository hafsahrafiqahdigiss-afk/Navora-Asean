import urllib.request, gzip
url='https://hzuyoaxyyzyawmolookw.supabase.co/storage/v1/object/public/journal/nv-wide4/f726630b/index.html.gz'
open('index.html','wb').write(gzip.decompress(urllib.request.urlopen(url).read()))
print('index ok')
