# Third-party notices

## Lunar

Selene uses derived terrain from NASA, GSFC and Arizona State University LROC and LOLA data. See the [CGI Moon Kit](https://svs.gsfc.nasa.gov/4720/) for credits. Lunar changes the perspective and lighting.

Weather and modelled air quality come from [Open-Meteo](https://open-meteo.com/) and the Copernicus Atmosphere Monitoring Service (CAMS). See [CAMS ENSEMBLE data providers](https://confluence.ecmwf.int/display/CKB/CAMS+Regional%3A+European+air+quality+analysis+and+forecast+data+documentation), [model coverage and attribution](https://open-meteo.com/en/docs/air-quality-api) and [service terms](https://open-meteo.com/en/terms). Lunar displays selected forecasts and US AQI. Commercial rights to code do not include commercial API access.

The original cursor outputs match the project cursor build. The three Orbit audio files match the project sound inputs. These matches establish file identity only. Artwork, sounds and screenshots remain outside the code grant.

## Synapse RC1

The following notices accompany the Android project dependency declarations. They are not a complete inventory of the distributed APK.

- [SQLCipher Android v4.17.0](https://github.com/sqlcipher/sqlcipher-android/blob/v4.17.0/LICENSE) by Zetetic LLC. Keep the [complete notice](third-party/SQLCipher-Android-LICENSE.txt) with binary distributions.
- [FreeRDP](https://github.com/FreeRDP/FreeRDP) uses [Apache License 2.0](third-party/FreeRDP-LICENSE.txt). Confirm the exact local AAR revision, included libraries, modification notices and any upstream NOTICE before repackaging.
- The Android build also references AndroidX. Review resolved dependencies, native libraries and packaged notices for the signed build.
- The desktop installer fetches PySide6 Essentials, cryptography and zeroconf during setup. Review their resolved versions and any bundled components separately.

The Lunar code licenses do not cover the separate Synapse downloads. Keep these notices with the relevant distributions and check the [release checklist](RELEASE-CHECKLIST.md) for outstanding work.
