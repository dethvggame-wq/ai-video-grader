# AI Video Grader

កែ color tone របស់ video ដោយគ្រាន់តែចុចជ្រើសស្ទីល ហើយ Claude ជាអ្នកគណនាការកែឲ្យ។

## ១. ដំឡើងកម្មវិធីចាំបាច់ (ធ្វើតែម្តង)

**Python 3.10 ឡើងទៅ** — ទាញយកពី https://www.python.org/downloads/
(Windows៖ ពេលដំឡើង ត្រូវធីក "Add Python to PATH")

**FFmpeg**
- Windows៖ បើក Terminal ហើយវាយ `winget install Gyan.FFmpeg` រួចបិទបើក Terminal ម្តងទៀត
- Mac៖ ដំឡើង Homebrew (https://brew.sh) រួចវាយ `brew install ffmpeg`

ពិនិត្យ៖ វាយ `ffmpeg -version` បើចេញលេខ version គឺត្រូវហើយ។

**Claude API key** — បង្កើតនៅ https://console.anthropic.com (ត្រូវបញ្ចូលលុយបន្តិចដើម្បីប្រើ)

## ២. ដំឡើង app (ធ្វើតែម្តង)

1. ពន្លា zip (ចុចស្តាំ → Extract All) ហើយទុក folder នៅកន្លែងអចិន្ត្រៃយ៍ ឧ. `Documents` (កុំលុប ឬផ្លាស់ទីវាក្រោយដំឡើង)
2. ចុចពីរដងលើ **install.bat** ហើយរង់ចាំរហូតឃើញ "DONE!"

## ៣. បើក app

ចុចពីរដងលើ icon **AI Video Grader** នៅលើ Desktop (ឬរកក្នុង Start Menu)។ App បើកក្នុងផ្ទាំងផ្ទាល់ខ្លួន គ្មានផ្ទាំង cmd។

**បើមានបញ្ហា** — ចុច **debug.bat** ដើម្បីមើល error ឬផ្ញើ file `app.log` ទៅ Claude។

**កុំឲ្យវាយ API key រាល់ដង** — កំណត់វាទុកម្តង៖
- Windows៖ `setx ANTHROPIC_API_KEY "sk-ant-..."` (បិទបើក Terminal ឡើងវិញ)
- Mac៖ បន្ថែម `export ANTHROPIC_API_KEY="sk-ant-..."` ទៅក្នុង `~/.zshrc`

## ៤. របៀបប្រើ

1. ដាក់ video ចូល
2. ជ្រើសស្ទីល និងទាញកម្រិតខ្លាំង
3. ចុច **Preview** — មើលរូបមុន/ក្រោយ
4. ពេញចិត្តហើយ ចុច **Export video** — ឯកសាររក្សាទុកក្នុង folder Videos (Windows) ឬ Movies (Mac)

## បន្ថែម preset ថ្មី

បើក `grader.py` ហើយបន្ថែមបន្ទាត់ក្នុង `PRESETS` ឧ.៖

```python
"Korean Drama": "a soft Korean drama look: bright, pastel, gentle pink skin tones, low contrast",
```
