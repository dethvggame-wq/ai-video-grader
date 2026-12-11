# AI Video Grader

កែ color tone របស់ video ដោយគ្រាន់តែចុចជ្រើសស្ទីល — ដំណើរការ offline ឥតគិតថ្លៃ។

## ១. ដំឡើងកម្មវិធីចាំបាច់ (ធ្វើតែម្តង)

**Python 3.10 ឡើងទៅ** — ទាញយកពី https://www.python.org/downloads/
(Windows៖ ពេលដំឡើង ត្រូវធីក "Add Python to PATH")

**FFmpeg**
- Windows៖ បើក Terminal ហើយវាយ `winget install Gyan.FFmpeg` រួចបិទបើក Terminal ម្តងទៀត
- Mac៖ ដំឡើង Homebrew (https://brew.sh) រួចវាយ `brew install ffmpeg`

ពិនិត្យ៖ វាយ `ffmpeg -version` បើចេញលេខ version គឺត្រូវហើយ។

## ២. ដំឡើង app (ធ្វើតែម្តង)

1. ពន្លា zip (ចុចស្តាំ → Extract All) ហើយទុក folder នៅកន្លែងអចិន្ត្រៃយ៍ ឧ. `Documents` (កុំលុប ឬផ្លាស់ទីវាក្រោយដំឡើង)
2. ចុចពីរដងលើ **install.bat** ហើយរង់ចាំរហូតឃើញ "DONE!"

## ៣. បើក app

ចុចពីរដងលើ icon **AI Video Grader** នៅលើ Desktop (ឬរកក្នុង Start Menu)។ App បើកក្នុងផ្ទាំងផ្ទាល់ខ្លួន គ្មានផ្ទាំង cmd។

**បើមានបញ្ហា** — ចុច **debug.bat** ដើម្បីមើល error ឬផ្ញើ file `app.log` ទៅ Claude។

## ៤. របៀបប្រើ

1. ចុចកណ្តាលអេក្រង់ ដើម្បីជ្រើស video
2. ចុចលើស្ទីលពណ៌ណាមួយនៅខាងស្តាំ — ឃើញលទ្ធផលភ្លាម (អូសខ្សែពណ៌សដើម្បីប្រៀបធៀប)
3. ទាញ **កម្រិតខ្លាំង** ឬបើក **កែពន្លឺ & ពណ៌ស្វ័យប្រវត្តិ** បើចង់
4. ចុច **Export video** ហើយជ្រើសកន្លែងរក្សាទុក

## ដាក់អក្សរមានចលនា

1. ចូល tab **🔤 អក្សរ** ហើយចុចលើ Template ណាមួយ
2. វាយអក្សរក្នុងប្រអប់ (Enter = បន្ទាត់ថ្មី), ជ្រើស Font, ពណ៌, Effect
3. អូសអក្សរលើរូបដើម្បីប្តូរទីតាំង; កំណត់ពេលបង្ហាញក្នុង "⏱ ពេលបង្ហាញ"
4. ចុច ▶ ដើម្បីមើល ហើយចុច **Export video**

Font ត្រូវការ internet តែលើកដំបូង (ទាញយកដោយស្វ័យប្រវត្តិ) រួចប្រើ offline បាន។

## ✂️ កាត់ video

1. ចូល tab 🔤 អក្សរ ឬ 🧩 ធាតុ (timeline បង្ហាញដុំ video ពណ៌ខៀវ)
2. ទាញ timeline ទៅកន្លែងចង់កាត់ ហើយចុច **✂️ កាត់** (ឬ S)
3. ចុចលើដុំ video ដែលមិនចង់បាន ហើយចុច **🗑** (ឬ Delete)
4. ទាញគែមដុំ video ដើម្បីកាត់ដើម ឬចុងបន្ថែម

## 🎬 Video ច្រើន, ល្បឿន, Export 4K
- ចូលផ្ទាំង **🎬 Video** → ចុច **➕ បន្ថែម video** (ជ្រើសបានច្រើន file) → video ថ្មីនៅចុង timeline
- ចុចលើដុំ video (ពណ៌ខៀវ) → កែល្បឿន 0.25x–4x, ⧉ ចម្លង, ◀ ▶ ផ្លាស់ទីតាំង, ✂️ កាត់, 🗑 លុប
- ចុច **💾 Export video** → ជ្រើស Resolution (រហូតដល់ 4K), Frame rate (រហូតដល់ 60fps), គុណភាព → ⬇ Export
- 4K / 60fps ប្រើពេល export យូរជាង (ពេលច្រើនអាស្រ័យលើកុំព្យូទ័រ)

## 🎨 ពណ៌, ✨ Effect, 🔀 Transition (ផ្ទាំង 🎬 Video)
- **🎨 ពណ៌**៖ ជ្រើស 🌐 Video ទាំងអស់ ឬ 🎬 តែដុំនេះ (ចុចលើដុំ video ជាមុនសិន) → ជ្រើសស្ទីល / Adjust
- **✨ Effect**៖ ចុចលើដុំ video → ជ្រើស Effect → ▶ មើលដុំនេះ
- **🔀 Transition**៖ ចុចសញ្ញា ＋ នៅចន្លោះដុំ video ក្នុង timeline → ជ្រើស Transition និងរយៈពេល
- ចុច **Space** ដើម្បី Play / Pause

## Logo, Sticker, Blur / Mosaic

1. ចូល tab **🧩 ធាតុ** ហើយចុច Logo / Blur / Mosaic ឬ Sticker
2. អូសលើរូបដើម្បីដាក់ទីតាំង · ទាញជ្រុងដើម្បីប្តូរទំហំ

**បិទមុខមនុស្សដែលកម្រើក (Keyframe)**
1. ដាក់ប្រអប់ Blur លើមុខ ហើយចុច **◆** នៅ timeline
2. ទាញ timeline ទៅពេលផ្សេង ហើយអូសប្រអប់ទៅលើមុខម្តងទៀត (keyframe បង្កើតដោយស្វ័យប្រវត្តិ)
3. ធ្វើម្តងទៀតរាល់ពេលមនុស្សផ្លាស់ទី — ប្រើ ◀ ▶ ដើម្បីលោតរវាង keyframe

## បន្ថែម preset ខ្លួនឯង (LUT)

1. ទាញយក file LUT (`.cube`) ពីអ៊ីនធឺណិត (ស្វែងរក "free cube LUT")
2. ក្នុង app ចុចកាត **＋ បន្ថែម LUT** — folder `my_presets` នឹងបើក
3. ដាក់ file `.cube` ចូល folder នោះ រួចចុច **🔄 ផ្ទុកឡើងវិញ**

Preset ក្នុង `my_presets` មិនត្រូវបានលុបពេល app update ទេ។

## សម្រាប់អ្នកអភិវឌ្ឍ — preset ក្នុង app

- `presets/color/*.json` — preset ពណ៌ (`name`, `icon`, `colors`, `filter` ជា FFmpeg filter)
- `presets/text/*.json` — Template អក្សរ (`name`, `icon`, `category`, `layer`)
- `presets/fonts.json` — បញ្ជី Font (ឈ្មោះ Google Fonts)
- `presets/motion/` — សម្រាប់ Motion effect នាពេលក្រោយ
