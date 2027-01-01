<p align="center"><img src="assets/starforge.png" width="96" alt="StarGazer icon"></p>
<h1 align="center">StarGazer</h1>
<p align="center">Tells you when there's something worth seeing up there, and only when the sky is clear.</p>

> **StarGazer used to be called StarForge.** It's the same app: installed copies update as usual and keep their settings. The repo and the download files still use the old name for now, so older versions can find the update.

![StarGazer on Windows](assets/windows.png)

StarGazer watches the ISS, the aurora, meteor showers and rocket launches for your spot, checks the cloud forecast, and pings you when it's worth stepping outside. Windows and Android, free and open source.

## What it does
- **Tonight**: one strip from sunset to sunrise with cloud cover, the Moon's path and everything on
- **Satellites**: ISS, Tiangong and Hubble passes for the week, with a sky map of the path
- **Aurora**: NOAA's Kp forecast next to what your place needs, and the chance within sight
- **Meteors**: each shower's best night and hour where you are, with moonlight counted in
- **Launches**: what's next worldwide, and which ones you could see from home
- **Alerts** go out only when the forecast says it's clear. You choose how clear, how high, how early, and quiet hours
- **Moving backgrounds**: starry night, satellites, aurora, falling stars or a rocket launch. They follow the category, or keep your favorite, or turn the motion off
- **Point mode** (Android): hold your phone up to see satellites, planets, stars and meteor radiants where they really are. Pick one and follow the arrow

![StarGazer on Android](assets/android.png)

## Install
Get the newest version from [Releases](https://github.com/LibexiL/StarForge/releases/latest).

- **Windows**: run `StarForge-Setup-vX.Y.Z.exe`. No admin needed. It isn't code-signed, so SmartScreen may ask: **More info → Run anyway**. There's a portable zip too, but that one can't update itself.
- **Android 8 or newer**: open `StarForge-X.Y.Z.apk` and allow installing from your browser when asked.

## Updates
Both apps look for a new release here a few times a day and check the download against the SHA-256 GitHub publishes before installing.

- **Windows** installs while its window is closed, or when you press **Restart to update**.
- **Android** asks for a tap the first time. After that, Android 12 and newer can install updates by themselves.

You can switch to "tell me first" or turn checks off in Settings.

## Where the data comes from
Clouds and place search: [Open-Meteo](https://open-meteo.com/). Aurora: [NOAA SWPC](https://www.swpc.noaa.gov/). Orbits: [CelesTrak](https://celestrak.org/). Launches: [The Space Devs](https://thespacedevs.com/). Meteor showers: the International Meteor Organization's working list. Passes, darkness, the Moon and planets are worked out on your device.

There's no account and no tracking. Your coordinates go only to Open-Meteo, to get your cloud forecast.

**Good to know:** the Kp your place needs, and how bright a satellite will look, are estimates. Launch times slip.

## Building
```
pip install -r requirements.txt
python run_starforge.py          # Windows app
python -m pytest                 # its tests
bash android/build.sh test       # checks the phone app against the Windows app's answers
bash android/build.sh            # builds the APK (needs Java 17+, no Android Studio)
```
**Releasing:** raise the version in `starforge/__init__.py` and in `android/app/AndroidManifest.xml` (also `versionCode`), add `release-notes/vX.Y.Z.md`, and push to `main`. GitHub tests both apps and publishes them together.

## License
MIT, see [LICENSE](LICENSE). The [Nunito](https://github.com/googlefonts/nunito) font is under the SIL Open Font License (`assets/fonts/OFL.txt`).

## More apps
- [BexHub](https://github.com/LibexiL/ForgeHub): install and update the Windows apps
- [RadarForge](https://github.com/LibexiL/RadarForge): weather radar for Windows and Linux
- [RadarForge for Android](https://github.com/LibexiL/RadarForge-Android): weather radar on your phone
- [SPC Helper](https://github.com/LibexiL/SPCForge): storm outlooks and watches
- [TremorTracker](https://github.com/LibexiL/QuakeForge): earthquake alerts
- [WetPaint](https://github.com/LibexiL/ThemeForge): one palette for your desktop
- [AndroHome](https://github.com/LibexiL/AndroForge): Android launcher
