S=/private/tmp/claude-501/s/350698144859/scratchpad/r; M=$S/mem.json; rm -rf $S; mkdir -p $S; cd ~/Projects/fenek-dil-kursu
n=0
while IFS='|' read -r kind from err hook; do n=$((n+1)); id=$(printf "%02d-%s" $n $kind)
 node tools/wordgames-reels.mjs $S/$id $kind $((n+40)) $from "$hook" $M $n $err </dev/null || echo FAIL $id
done <<'L'
wheel|0|0|5 Almanca kelime. Kaçını bilirsin?
cross|0|0|Bu Almanca bulmacayı çözebilir misin?
wheel|7|1|Bot bile birinde yanıldı. Ya sen?
cross|0|0|Cevabı benden önce söyle!
wheel|18|0|Almancan ne kadar iyi? Hemen test et!
cross|0|0|Bu 5 Almanca kelimeyi biliyor musun?
wheel|12|0|İlk harfi benden, gerisi senden!
cross|0|0|Süre dolmadan bulabilir misin?
wheel|3|1|Üçüncü soruda bot yanıldı. Sen bildin mi?
cross|0|0|Almanca bilenler 5'te 5 yapar mı?
wheel|21|0|Harf harf Almanca. Hazır mısın?
cross|0|0|Türkçesi bu. Almancası ne?
wheel|9|0|3 saniyede Almancasını bul!
cross|0|0|Kahve molası bulmacası: 5 kelime
wheel|15|1|Botu yenebilir misin?
cross|0|0|Kaçıncı kelimede takıldın?
wheel|5|0|Almanca öğrenenler, bu tur sizin!
cross|0|0|Bugünün bulmacası: kaç puan aldın?
wheel|19|0|Bu çemberi tamamlayabilir misin?
cross|0|0|Arkadaşınla yarış: kim önce bilecek?
L
