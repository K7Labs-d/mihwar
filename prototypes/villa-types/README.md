# تصاميم الفلل في بليندر

أربعة تصاميم فلل حديثة، واحد لكل نوع قطعة في المخطط، مبنية بالكود في بليندر. المقاسات مأخوذة من القطع الفعلية، والباقي (الارتفاعات والمواد والتشجير) تصميمي.

| النوع | قطعة التصميم | المصدر |
|---|---|---|
| داخلية | 20.5 × 32.4 م | `build.py` (الفيلا الأولى 16.5 × 21.85 م) |
| زاوية | 29 × 28.4 م | `villa_types.py` |
| شارع رئيسي | 20 × 32 م | `villa_types.py` |
| صغيرة | 19.5 × 16.7 م | `villa_types.py` |

## التشغيل على جهازك (بليندر 4.2 أو أحدث)
الأوامر تُشغَّل من مجلد المشروع. `RENDERS` اسم مجلد المخرجات.

```
blender -b -P villa_types.py -- RENDERS preview inner:street
blender -b -P villa_types.py -- RENDERS final inner:street,corner:street,main:street,compact:street
blender -b -P villa_types.py -- RENDERS ultra inner:aerial
blender -b -P villa_types.py -- RENDERS preview inner:orbit        # فيديو دوران حول الفيلا
blender -b -P build.py -- RENDERS final hero,dusk2,yard,pool,aerial  # الفيلا الأولى
```

- **الجودة**: `preview` سريعة، و`final` بدقة 1920×1200، و`ultra` بدقة 3840×2400 وعينات أكثر.
- **الكرت**: السكربت يختار تلقائيًا أول خلفية رسم يلقاها بليندر (OptiX ثم CUDA ثم HIP...)، ويطبع سطر `RENDER DEVICE` يقول وش استخدم. لو طلع `CPU`، افتح بليندر ← Edit ← Preferences ← System وفعّل OptiX.
- **الأداء**: ما قست السرعة على كرتك. شغّلت التجربة هنا على معالج فقط (24 ثانية للمعاينة، وبين 2.5 و6.5 دقائق للنهائي).
- **بدون تثبيت بليندر**: `pip install bpy` ثم `python villa_types.py RENDERS preview inner:street`.

## الملفات
- `build.py`: الأجزاء المشتركة (جدران، نوافذ، خامات، تشجير، إضاءة) والفيلا الأولى.
- `villa_types.py`: الأنواع الأربعة، ولقطات الشارع والمنظر الجوي ولقطة الدوران.
- `export_types.py`: يصدّر الأنواع الأربعة كصناديق لكل خامة إلى `types.json`، وهو اللي تقرأه صفحة العرض.

## للتطوير
- كل تصميم دالة `build_*` في `villa_types.py`. الإحداثيات بالمتر: X على امتداد واجهة القطعة، وY من الشارع للداخل، وZ للأعلى.
- بعد أي تعديل شغّل `export_types.py` عشان تتحدث الصفحة.
- الخامات نودات في `build_materials` داخل `build.py`، وإضاءة المشهد في `lighting`.
