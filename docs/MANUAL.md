# Planetarium Lab 3D (PL3D) · User manual

Version 1.0.0, 2026. Marco Galli ([ORCID 0009-0000-2569-1168](https://orcid.org/0009-0000-2569-1168)), Hit It Off.

*Versione italiana: [MANUALE.md](MANUALE.md).*

![The Solar System in Planetarium Lab 3D](immagini/01-sistema-solare.jpg)

Planetarium Lab 3D is a three-dimensional astronomy experiment bench. The program runs on the user's own computer and is used from the browser: a computing engine written in Python, built on the reference scientific libraries (REBOUND, REBOUNDx, galpy, Astropy, Skyfield), computes positions, orbits and stellar evolution; the interface shows them in a three-dimensional scene. Every quantity in the panels carries its source. The program is free and contains only data whose licence permits redistribution; protected data are added as described in section 12.

This manual describes the installation with Docker, building from source, changing the port and finally how to use the program.

## Contents

1. [Requirements](#1-requirements)
2. [Installation](#2-installation)
3. [Building the image from source](#3-building-the-image-from-source)
4. [Changing the port](#4-changing-the-port)
5. [The interface](#5-the-interface)
6. [Moving around the scene](#6-moving-around-the-scene)
7. [The views: from the Solar System to the Universe](#7-the-views-from-the-solar-system-to-the-universe)
8. [Celestial bodies, search and the data panel](#8-celestial-bodies-search-and-the-data-panel)
9. [Time and simulation](#9-time-and-simulation)
10. [Experiments](#10-experiments)
11. [Measure, checks, language and information](#11-measure-checks-language-and-information)
12. [Included data, protected data and substitutes](#12-included-data-protected-data-and-substitutes)
13. [Licence](#13-licence)

## 1. Requirements

| | |
|---|---|
| Operating system | 64-bit Windows 10 (22H2) or Windows 11, macOS, Linux |
| Software to install | Docker Desktop (Windows, macOS) or Docker Engine (Linux) |
| Disk space | at least 10 GB free |
| Memory | 8 GB recommended |
| Browser | up-to-date Chrome, Edge, Firefox or Safari, with WebGL 2 |
| Internet | to download Docker Desktop and the program; afterwards only to update the catalogues and to download protected data |

The graphics card must support WebGL 2, available in every recent browser. The program works offline, the planets' moons included; the network is needed only for the «Update the catalogues» and «Download the moons' data» buttons and to download a protected dataset (section 12).

## 2. Installation

Planetarium Lab 3D is distributed as a ready-made Docker image: Docker runs it in an isolated container, with the same libraries on every computer, and all redistributable data are included. Step-by-step instructions for Windows, including the installation of Docker Desktop and frequent problems, are in the **ISTRUZIONI.html** file of the program folder; a summary follows.

### 2.1 Install Docker Desktop (once)

1. Open [docs.docker.com/get-docker](https://docs.docker.com/get-docker/) and download **Docker Desktop** for your system.
2. Run the installer, accepting the proposed settings. On Windows the installer enables WSL 2 if missing and may ask to restart the computer.
3. Start Docker Desktop and wait until, at the bottom left of its window, it shows that the engine is running («Engine running»).

On Linux, install Docker Engine with the Compose plugin following the same page.

### 2.2 Download Planetarium Lab 3D

1. Open the project page on GitHub and its **Releases** section (https://github.com/marcogalli72/planetarium-lab-3d/releases).
2. Download the file `planetarium-pro-1.0.0.zip` from the latest published version.
3. Right-click the file, choose **Extract All** and select a folder, for example `Documents`. This gives the **Planetarium Lab 3D** folder, which can be moved anywhere.

The folder contains the files **1 - Installa Planetarium.bat** (install), **2 - Avvia Planetarium.bat** (start), **3 - Arresta Planetarium.bat** (stop) and **4 - Disinstalla Planetarium.bat** (uninstall), the **ISTRUZIONI.html** instructions, the image archive `planetarium-pro-1.0.0.tar.gz`, the settings files `docker-compose.yml` and `.env`, the `dati_aggiuntivi` folder (section 12), the licence and the additional terms.

### 2.3 Install (once)

1. With Docker Desktop running, double-click **1 - Installa Planetarium.bat**. If Windows shows the warning «Windows protected your PC», choose **More info**, then **Run anyway**.
2. The black window loads the `planetarium-pro:1.0.0` image into Docker; when it finishes, within one to five minutes, it shows «Installazione completata» (installation completed).

### 2.4 Start and stop

- **Start:** double-click **2 - Avvia Planetarium.bat**. The browser opens by itself at **http://localhost:1250**. At first start the program prepares its data in a Docker volume, copying them from the reference copy contained in the image after checking their SHA-256 fingerprints: JPL DE440 and satellite ephemerides, Gaia, GCNS and HYG catalogues, exoplanets, asteroids and comets, nebulae. It downloads nothing, but takes a few minutes; a message at the bottom shows the progress, and the views that depend on a file still being prepared say so and become available by themselves when it is ready.
- **Loading the stars:** every time the page opens, the browser receives and draws the stars of the solar neighbourhood and, in the Galaxy view, almost three million Gaia stars. Depending on the computer and the graphics card, loading takes from a few seconds to a few minutes; meanwhile the scene can already be used and the stars appear progressively.
- **Stop:** double-click **3 - Arresta Planetarium.bat**. The data stay in the Docker volume and later starts take a few seconds.
- The container restarts by itself when Docker Desktop opens, until it is stopped.

On macOS and Linux, from a terminal opened in the program folder:

```
docker load -i planetarium-pro-1.0.0.tar.gz
docker compose up -d
```

then open **http://localhost:1250** in the browser; the first command is run only once, and `docker compose stop` stops the program.

### 2.5 Uninstall

1. Double-click **4 - Disinstalla Planetarium.bat** and confirm with the **S** key: the program and its data are removed from Docker.
2. Delete the **Planetarium Lab 3D** folder.

## 3. Building the image from source

Users who prefer to build the image from the code download the repository from the project page (**Code** button, **Download ZIP**, or with Git) and, in its folder, run:

```
docker compose up -d --build
```

On Windows a double click on **Avvia Planetarium.bat** in the repository folder is enough. The first build takes a few minutes, because it downloads the libraries and compiles REBOUND and REBOUNDx. The large files of the reference data copy are not in the repository: at first start the program takes them from the Zenodo record named in `dati_base/elenco.json` or, failing that, from the original sources, and checks them in both cases (`strumenti/ZENODO.md`).

## 4. Changing the port

The program answers on port **1250** of the computer. If another program already uses it, the start fails and the black window reports it, naming the port. In that case choose another port:

1. Stop the program if it is running.
2. In the program folder, open the **`.env`** file with Notepad (right-click, **Open with**, **Notepad**).
3. Replace the number in the line `PORTA=1250` with a free port, for example:

   ```
   PORTA=1260
   ```

4. Save the file and double-click **2 - Avvia Planetarium.bat** again. The browser opens at the new address, in this example **http://localhost:1260**.

To find out whether a port is already in use, in PowerShell:

```
Get-NetTCPConnection -LocalPort 1250 -ErrorAction SilentlyContinue
```

If the command prints nothing, the port is free. Choose a number between 1024 and 49151 not used by other programs.

On macOS and Linux, edit the same `.env` file (in the macOS Finder, files whose name starts with a dot are shown with Command, Shift and full stop), then run `docker compose up -d`. Inside the container the port stays 1240: only the computer's port changes.

## 5. The interface

![Saturn with its data panel](immagini/02-saturno.jpg)

The interface has three parts.

**The top bar**, from left to right:

| Control | Purpose |
|---|---|
| Search field | finds planets, moons, asteroids, comets, stars, nebulae and galaxies by name (section 8) |
| Experiments | opens the experiments box (section 10) |
| Measure | measures the distance between two bodies (section 11) |
| Solar System, Galaxy, Local Group, Universe | take the view to the four scales (section 7) |
| Size | enlarges planets and moons 10 or 100 times to make them visible; «True» shows them to scale |
| Checks | opens the comparisons with external references and the list of data files (section 11) |
| IT, EN | interface language |
| Info | name, version, author, licence, included data and protected data (section 12) |

**The scene**, in the middle, with the **Navigation only** button at the top left and the data panel on the right when a body is selected. When sizes are enlarged, a yellow notice reminds you that the drawing is not to scale, while measurements and data remain true.

**The bottom bar**: direction of time and simulation start, speed, check boxes for moons, trails, habitable zone, arms and bar of the Milky Way, nebula filter, asteroids and comets box, limiting magnitude of the stars, date and time in UTC with the **Go** and **Now** buttons.

## 6. Moving around the scene

### Mouse and touchpad

| Action | Effect |
|---|---|
| Drag with the left button | rotate the view around its centre |
| Drag with the right button (or both) | move sideways |
| Wheel | move closer or further away |
| Still click on a body | open its data panel |
| Double click on a body | fly to the body and follow it |

A click selects only if the pointer stays still: if it moves more than 8 pixels between press and release, the gesture counts as a drag and selects nothing. The browser menu does not appear on the scene.

### Keyboard

| Keys | Effect |
|---|---|
| Arrows | rotate |
| Shift and arrows | move sideways |
| + and −, or Page Up and Page Down | move closer or further away |
| Space bar | start or stop the simulation |

The movement continues while the key is held down. The keys do nothing while you are typing in a field or when a window is open.

### Navigation only

The **Navigation only** button, at the top left, makes the scene ignore clicks: you can rotate, move and zoom without selecting stars or planets by mistake, which helps especially with a touchpad. In this mode, choose a body with the search. The browser remembers the choice; a second click on the button turns it off. Resting the pointer on the button shows the state of the mode and the mouse and keyboard controls.

## 7. The views: from the Solar System to the Universe

The four buttons of the top bar take the view to different scales, each with its own physical model, stated in the panel that opens.

**Solar System.** The Sun, planets, moons, dwarf planets, asteroids and comets at the positions of the JPL DE440 ephemerides for the date shown. The stars of the solar neighbourhood (Gaia Catalogue of Nearby Stars and HYG) form the background and can be selected; the «Stars down to magnitude» slider sets how many are drawn.

**Galaxy.** The Milky Way with almost three million Gaia DR3 stars, the mass model of McMillan (2017), the rotation curve and the orbit of the Sun. The **Arms and bar** check box shows the spiral arms (Reid and colleagues, 2019) and the central bar (Wegg and colleagues, 2015).

![The Milky Way with arms and bar](immagini/03-galassia.jpg)

**Local Group.** The Milky Way, Andromeda, the Triangulum Galaxy and the Large Magellanic Cloud, with 2500 Monte Carlo realisations drawn from the measurement uncertainties (method of Sawala and colleagues, 2025): the panel shows the probability of a merger with Andromeda within the next 10 billion years and how it changes over time.

![The Local Group and the probability of a merger with Andromeda](immagini/04-gruppo-locale.jpg)

**Universe.** Cosmic expansion with the ΛCDM model of Planck 2018 or with the evolving dark energy of DESI DR2: scale factor over time, age of the Universe, Hubble constant and deceleration parameter.

![The expansion of the Universe](immagini/05-universo.jpg)

The **nebulae** are shown all together or by type with the **Nebulae** menu of the bottom bar; «none» hides them. The program includes 707 nebulae of the Milky Way from the OpenNGC catalogue and from the supernova remnants of Ranasinghe and Leahy (2023): emission regions, reflection, dark and planetary nebulae, supernova remnants and diffuse nebulae, that is, those which OpenNGC does not classify as emission or reflection. The 287 nebulae with a measured distance occupy their place in space; the others are drawn as directions on the sky seen from the Sun. With the protected catalogues installed (section 12) there are about 7300 nebulae.

## 8. Celestial bodies, search and the data panel

To open the data of a body:

1. type its name in the search field at the top (for example «Saturn», «Proxima Centauri», «Orion Nebula», «Andromeda») and choose the result; or
2. click the body in the scene (with «Navigation only» off).

The panel on the right gathers physical properties, orbit, position at the instant shown and, for the planets, the surface map. Every value has its source next to it. The coloured labels tell what kind of value it is: **measured data** for observed values, **model** for values computed by a physical model, **indicative** for parts that are only illustrative, such as the appearance of some surfaces. The × button closes the panel.

The **Asteroids and comets** box chooses which small bodies to show: largest, main belt, main comets, all comets, numbered, unnumbered, with their known orbits.

## 9. Time and simulation

- **Date:** type date and time (UTC) in the bottom bar and press **Go**; **Now** returns to the present instant. The ephemerides cover the years from 1849 to 2150.
- **Simulation:** the ▶ button (or the space bar) starts the REBOUND N-body engine; the button next to it reverses the direction of time.
- **Speed:** the menu sets how much simulated time passes in one real second, from real time to 100 years per second; in the stellar evolution experiments it reaches one billion years per second, with the change of method stated on screen.
- **Trails** draws the paths of the bodies; **Moons** adds the 18 major moons, with initial states from the JPL satellite ephemerides (JUP365, SAT441, URA184, NEP098, PLU060, from 1849 to 2150), already included in the program; **Habitable zone** shows the band around the Sun where water can be liquid (Kopparapu and colleagues, 2014).

## 10. Experiments

![The experiments box](immagini/06-esperimenti.jpg)

The **Experiments** button opens the box on the left. Every experiment starts from the real positions at the date shown; with the comparison on, the real Solar System stays drawn as dashed outlines.

**Physics.** General relativity, the oblateness of the bodies (J2 and J4) and the Earth tides can be switched on and off to see their effect.

**Modified bodies.** With a body selected, the «Experiment» section of its panel changes its mass, radius and orbit. **Start the experiment** applies the changes; **Back to real physics** cancels them.

**Stellar evolution.** The Sun follows its evolutionary track to the white dwarf stage; a different initial mass can be chosen. The tracks are computed with the SSE formulae of Hurley, Pols and Tout (2000), or read from the MIST tracks when these are installed (section 12); the panel states the model in use.

**Scenarios.** A scenario can be saved to a file, opened again and exported to a Python notebook that recomputes it with REBOUND.

**Guided experiments:**

| Experiment | What it shows |
|---|---|
| Apophis in 2029 | the close passage of the asteroid by the Earth on 13 April 2029, with a push of your choice |
| Kirkwood gaps | the gaps in the asteroid belt at the resonances with Jupiter |
| Gliese 710 in the Oort cloud | the passage of the star in about 1.29 million years and its effect on 10,000 comets |
| Planet Nine | the hypothesis of Batygin and Brown, the objection of Napier and colleagues and the measurement on distant trans-Neptunian objects |
| From star to black hole | the evolution of a massive star and the mass of its remnant |
| The event horizon | the image of a black hole computed ray by ray |
| From nebula to stars | the birth of a cluster from a gas cloud (illustrative version) |

**The event horizon.** Every pixel is a light ray traced backwards in Schwarzschild spacetime, until it reaches the horizon, the accretion disc or the real sky. You choose the black hole, the observer distance, the inclination and the disc; the table gives the physical scales for the chosen mass.

![The event horizon](immagini/07-orizzonte-eventi.jpg)

**From star to black hole.** Choose the initial mass and press **Start**: the star follows its evolutionary track (SSE or MIST) on the Hertzsprung-Russell diagram until the collapse, and the remnant mass follows the prescriptions of Fryer and colleagues (2012). The slider below the controls moves along the evolution.

![From star to black hole](immagini/08-stella-buco-nero.jpg)

**From nebula to stars.** Choose the mass, temperature and density of the cloud and the star formation efficiency. If the cloud exceeds the Jeans mass it contracts within the free-fall time; stars are born with the Kroupa initial mass function and each follows its own evolutionary track (SSE or MIST). The Jeans mass, the free-fall time, the stellar masses and their evolution are computed; the birth times, the positions and the dispersal of the gas are illustrative, and declared as such.

![From nebula to stars](immagini/09-nebulosa-stelle.jpg)

## 11. Measure, checks, language and information

**Measure.** The button opens the distance measurement between two bodies: choose them from the menus or click their names in the scene; the click fills the highlighted field. The distance is the geometric distance between the centres at the instant shown.

**Checks.** The window compares the program's results with external references (JPL Horizons, NASA, IAU and the literature), each with a threshold fixed before the comparison, and runs them on request. The «Data and sources» section lists the files in use with their origin, SHA-256 fingerprint and licence; the **Update the catalogues** button downloads them again from their sources and replaces a file only if the new one passes the checks; the **Download the moons' data** button downloads the satellite ephemerides again from JPL (about 575 MB) under the same rule.

**Language.** The **IT** and **EN** buttons change the interface language; the browser remembers it.

**Info.** The window shows the name, version, year, author with ORCID, research group and licence, the list of included data with their licences and the protected data section, described in section 12.

![The Info window](immagini/10-info.jpg)

## 12. Included data, protected data and substitutes

Planetarium Lab 3D is free and contains only data whose licence permits redistribution: JPL ephemerides and small bodies, ESA Gaia catalogues, HYG, the NASA Exoplanet Archive, OpenNGC nebulae and the supernova remnants of Ranasinghe and Leahy (2023). The list, with licences and citations, is in the Info window and in the `dati_base/LICENZE_DATI.md` file.

Three datasets have no licence that permits redistribution and are not included. The program replaces them with open models and catalogues, and every function remains available:

| Protected dataset | Rights holder | Substitute used when the dataset is missing |
|---|---|---|
| MIST v1.2 evolutionary tracks | MIST (J. Choi, A. Dotter and colleagues), mist.science | SSE formulae of Hurley, Pols and Tout (2000) in the COSMIC code (MIT licence), up to 150 solar masses |
| Pecaut and Mamajek dwarf sequence | E. E. Mamajek | temperature from the Gaia colour with the relation of Casagrande and colleagues (2021), joined to the median Gaia DR3 GSP-Phot temperatures for the hottest and coolest stars; Ballesteros (2012) formula for the B − V colour of Hipparcos-only stars |
| Nebula catalogues (WISE, Magakian, Lynds, HASH, Chornay and Walton, Gonzalez-Santamaria and colleagues, Green, Kuhn and colleagues) | catalogue authors, distributed by the CDS VizieR service | OpenNGC (CC BY-SA 4.0) and the supernova remnants of Ranasinghe and Leahy (2023, CC BY 4.0): 707 nebulae, 287 with a distance, instead of about 7300 |

When a protected dataset is installed, the program uses it instead of the substitute; panels, experiments and checks state the model or catalogue in use. The check of planetary nebula distances compares two protected catalogues and runs only when they are installed.

### 12.1 Installing a protected dataset

Users who obtain the authorisation of the rights holder install the dataset in either of the following ways. In both, the program recognises the originals by their format and by the SHA-256 fingerprint of the published version, checks them and integrates them with no further steps.

1. **With the button.** In the Info window, «Protected data» section, press **I am authorised: download and install** next to the dataset. The window that opens shows the legal statement; the **Download and install** button becomes active once the box «I declare that I hold the rights holder's authorisation to obtain and use this dataset» is ticked. The program downloads the originals from the rights holder's source into the additional data folder and integrates them; the progress appears in the same section.
2. **With the folder.** Copy the originals received from the rights holder into the `dati_aggiuntivi` folder, next to the start files. The program looks for them at every start; to integrate them at once, press **Search the folder** in the Info window. If some files of a dataset are missing, the window lists them; a file that differs from the expected version is reported as not recognised and blocks nothing.

### 12.2 Legal statement

> Planetarium Lab 3D is distributed free of charge under the GPL-3.0 licence and includes only data whose licence permits redistribution. Data from the European Space Agency's Gaia mission are included in accordance with the CC BY-NC 3.0 IGO licence, which permits their use for non-commercial purposes; any commercial use, including indirect use, requires prior authorisation from ESA.
>
> Data marked as «protected» are neither included in the program nor supplied by its authors, who merely indicate the source from which the rights holder makes them available. Obtaining, downloading and using such data are subject to the authorisation of the respective rights holders, which the user must obtain in advance, at the user's own care and under the user's sole responsibility. By starting the download of a protected dataset, or by placing it in the additional data folder, the user declares to hold such authorisation.
>
> The authors of the program accept no liability for any acquisition, download or use of protected data carried out without the rights holders' authorisation or in breach of the conditions they have set.

## 13. Licence

Copyright (C) 2026 Marco Galli (ORCID 0009-0000-2569-1168), Hit It Off. Planetarium Lab 3D is distributed under the GNU General Public License 3.0 (`LICENSE` file), the licence of REBOUND and REBOUNDx, with the section 7 additional terms (`TERMINI_AGGIUNTIVI.md` file): attribution must be preserved, modified versions must be marked as such and carry a different name, and the names «Planetarium Lab 3D», «PL3D», «Hit It Off» and the logo remain reserved. The official version is only the one published by the author. The SSE code of COSMIC and the coefficients of the Casagrande relation from the colte code are distributed under the MIT licence. The data licences are in `dati_base/LICENZE_DATI.md`.
