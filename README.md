
![](https://encrypted-tbn0.gstatic.com/images?q=tbn:ANd9GcSeSXMeF8iPLK-hW7d0MO3tQBDQKW6BsR2TpGj79RekI_sxZDFEMXYqPuBs&s=10)

type shit you know what i mean


## Requirements

- Linux with Wayland
- wtype
- [voxtype](https://voxtype.io/)

## Run

```bash
python3 api.py
```

Open `http://localhost:8765` and allow microphone access.

## Controls

- **Hold the phone button** to record.
- **Release it** to transcribe and type the text.
- **ENTER** sends the Return key.
- **ESC** sends the Escape key.

## Notes

The server listens on `0.0.0.0:8765` and has no authentication, so only expose it on trusted networks. Audio files are temporary and removed after transcription.


## inspo
<video controls>
  <source src="api_call_DeGL3qSIIoZ.mp4" type="video/mp4">
  Your browser doesn’t support embedded video.
</video>
<!--https://www.instagram.com/reel/DeGL3qSIIoZ/-->
