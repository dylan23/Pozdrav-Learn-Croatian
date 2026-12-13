# Pozdrav!

learn croatian travel phrases with sinclair, your talking guide. 400 phrases, daily practice with spaced repetition, travel scenarios and a pronunciation guide

## run

```
python app.py
```

optional online mode: `pip install anthropic` and paste an API key under the chat box, otherwise sinclair uses his offline brain

progress saves to `%APPDATA%\CroatianTravelWords`

## build exe

`pip install pyinstaller pillow` then run `build.bat`, you get `dist\Pozdrav.exe`

## tests

```
python -m unittest test_learning
```
