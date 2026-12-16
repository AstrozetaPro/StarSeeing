# StarSeeing

**Plan a long-exposure deep-sky session by the hour, from blue light to the near infrared.** StarSeeing estimates the atmospheric full width at half maximum (FWHM) of a star in arcseconds. A lower line means a tighter atmospheric image. A narrower green band indicates steadier seeing within the hour.

On 1,302 matched station-hours at two Chilean observatories, StarSeeing v6 achieved **10.4% lower mean absolute error** than a calibrated, simplified optical-turbulence forecast and **16.0% lower error** than a forecast based on each site's historical median. [See the comparison and limits](#forecast-accuracy).

## Run locally

Use Python 3.9 or later with time zone data, curl on your PATH, and a modern browser. The viewer bundles its model weights and Astronomy Engine. No Python packages, build step or API key are needed on macOS or Linux with a system time zone database.

```sh
git clone https://github.com/AstrozetaPro/StarSeeing.git
cd StarSeeing
python3 Seeing-service.py
```

Open **[http://127.0.0.1:18638/](http://127.0.0.1:18638/)** and click **Refresh forecast**. Leave the process running while using this mode. Press Ctrl+C to stop.

**Optional on macOS** — Run `./Start-Seeing.command` from the project directory instead of the foreground server. This requires /usr/bin/python3 with Python 3.9+ and installs a user LaunchAgent. Close Terminal, then open the same address. macOS holds the local socket and starts the helper only for requests. The helper exits after the batch. Run `./Start-Seeing.command --remove` to uninstall. Browser data stays on the device.

## Read the forecast

The interface starts in English. Use the language button in the header to switch to Chinese. The two editable examples are **Yunnan** (25.9112° N, 101.7862° E) and **Nanjing** (32.1219° N, 118.9606° E). Both use the same model. Set aperture height above local ground, including the building height for rooftop setups. Leave the calibration factor at 1 unless you have comparable atmospheric measurements.

- Compare stacked 24, 48 or 72 hour plots on a common scale starting at zero. Each site uses local time. Hover or use the arrow keys to inspect an hour.
- The line estimates hourly median seeing. Green shading estimates the 10th to 90th percentiles of short-term seeing within ±30 minutes. It describes variability within the hour. Forecast uncertainty is separate.
- Shaded astronomical night begins when the Sun is more than 18° below the horizon. Purple marks moonless intervals with the Moon's upper limb below an unobstructed horizon. A three-hour recommendation helps choose a continuous run.
- Select B 450, O III 500.7, G 550, R 650, H alpha 656.3, S II 672.4, IR 742 or IR 850 nm. Changing wavelength or fixed target altitude recomputes the chart locally. The default is G at zenith.

The forecast isolates atmospheric turbulence. Clouds, moonlight, guiding, telescope shake, focus, internal heat, diffraction and sampling can change the images you record. A rooftop wake or dome plume may be much smaller than a weather grid cell.

## Forecast accuracy

StarSeeing combines [GFS](https://open-meteo.com/en/docs/gfs-api) and [ECMWF IFS](https://open-meteo.com/en/docs/ecmwf-api) profiles with surface heat flux, stability between 2 and 80 m, vector wind shear and upwind terrain sampled at 12 bearings and four distances. It estimates turbulence by layer and applies a shared calibration. With both profiles and sufficient low-level data, shallow boosted trees help flag underestimates in poor conditions. The correction shrinks when weather falls outside the training distribution.

The live model can also use [meteoblue](https://content.meteoblue.com/en/private-customers/website-help/outdoor-and-sports/astronomy-seeing) jet winds, temperature, humidity, disturbed-layer boundaries and temperature gradients. Its Arc Sec. value is kept separately for comparison. Only one forecast line is plotted.

| Forecast at 500 nm, zenith | MAE | RMSE |
| --- | ---: | ---: |
| Historical site median | 0.2621″ | 0.3849″ |
| Simplified profile model, scale calibration | 0.2634″ | 0.3587″ |
| Simplified profile model, log calibration | 0.2458″ | 0.3471″ |
| StarSeeing v5 | 0.2213″ | 0.3122″ |
| **StarSeeing v6** | **0.2202″** | **0.3060″** |

The calibration used 5,984 station-hours from May 2025 through March 2026. The retrospective test matched 25 [forecast cycles](https://open-meteo.com/en/docs/single-runs-api) in 2026, leads 0–71 hours, with hourly medians from [Paranal DIMM](https://www.eso.org/sci/facilities/paranal/astroclimate/asm-instruments.html) and [La Silla RINGSS](https://archive.eso.org/wdb/help/eso/ambient_lasilla.html). The simplified baseline adapts [Osborn & Sarazin, equations 2–7](https://arxiv.org/abs/1809.08005) to sparse pressure levels and blends the available turbulence integrals. The original full-resolution implementation was not tested. Resampling forecast cycles 10,000 times gave a 95% interval of 0.012–0.042″ for MAE reduction against the log-calibrated baseline.

**Where the model struggles.** Of 87 hours worse than 1.5″, v6 identified 15, up from 7 with v5. False alarms rose from 3 to 7. At [Maunakea](http://mkwc.ifa.hawaii.edu/current/seeing/), excluded from fitting, MAE on 740 stitched hours increased from 0.2263″ to 0.2278″. The 86 single-run hours overlap this sample. These development results cannot establish performance at every site. Archived tests omit live meteoblue adjustments. There is no matched head-to-head accuracy ranking against finished meteoblue or 7Timer! forecasts.

## Why wavelength matters in a city

An IR-pass filter can reject much of the visible glow from urban lighting. This can make a real difference for targets with strong red or infrared emission. [Near-infrared sky measurements](https://ojs.srce.hr/geofizika/article/view/16357) found much less artificial contamination in parts of the 700–1000 nm range. Local lamp spectra, natural [airglow](https://www.eso.org/sci/facilities/paranal/sciops/CALISTA/OH.html), target spectrum and camera sensitivity still matter. A 742 nm long-pass filter admits a range of wavelengths. The chart evaluates a single wavelength and does not predict background brightness, contrast or detector signal.

The usual Kolmogorov law scales seeing as **(λ / 500 nm)⁻⁰·²**. Finite turbulence outer scale can change this dependence. StarSeeing uses a seeing-dependent visible exponent estimated from 68 distinguishable marker groups in [SDSS Figure 5](https://arxiv.org/pdf/1805.02845#page=10). The solver iterates for the 616.6 nm width r in arcseconds using α ≈ −0.141 − 0.254 / clamp(r, 1, 2).

**Near-infrared correction.** We digitized 37 paired stellar measurements from nine exposures across four Paranal nights in [García-Lorenzo et al., Appendix B](https://arxiv.org/pdf/2402.19337#page=20) and [Pulido Torres, Appendix C](https://riull.ull.es/xmlui/handle/915/38446). We interpolated neighboring bands where necessary, took the median width ratio per exposure, then weighted nights equally. A shared fit gives **α ≈ −0.356** for 742 and 850 nm in excellent seeing.

| FWHM relative to 500 nm | Fixed −0.20 | Observed | IR fit | Leave-one-night-out ratio MAE |
| --- | ---: | ---: | ---: | ---: |
| 742 nm | 92.4% | 86.9% | 86.9% | 0.0134 |
| 850 nm | 89.9% | 82.8% | 82.8% | 0.0110 |

For a 500 nm forecast of 0.75″, this gives about 0.65″ at 742 nm and 0.62″ at 850 nm. The correction applies fully from 0.52 to 0.86″ and tapers linearly to zero at 0.35 and 1.08″. These boundaries are engineering choices. Outside them the visible model applies, with 850 nm extrapolated. Both bands worsened on one of the four held-out nights relative to the visible fit. The focal-plane measurements include instrumental and dome effects. This small study tests wavelength ratios only.

## Check the results

Run `python3 verify.py` offline to recompute the reported errors from [hourly predictions](validation.csv), [visible fit results](visible.csv) and [IR pairs](infrared.csv). The script scores saved predictions and refits the IR exponent. Model training and raw observatory archives are outside this release.

## Data and privacy

Site settings and saved forecasts stay in browser storage. Refresh and Retry send coordinates and weather parameters to Open-Meteo and, via the local helper, coordinates to meteoblue. Terrain requests include nearby sample points. Enabling the optional [7Timer!](https://7timer.info/doc.php) comparison sends coordinates rounded to three decimals on the next refresh. The helper binds only to loopback. There is no scheduled weather polling.

The browser keeps up to 90 days of manual comparison records, pruning on access. Exports include coordinates. Review them before sharing. The repository ignores local exports by default.

Weather and terrain data via [Open-Meteo](https://open-meteo.com/) ([CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)), NOAA GFS and ECMWF IFS. The free services are intended for noncommercial use. Check each provider's terms before deployment. The optional meteoblue parser depends on the public page layout. [Astronomy Engine](https://github.com/cosinekitty/astronomy) is bundled with its MIT notice in Seeing.html.
