{
  description = "Soundboard button: ESP32-S3 microSD MP3 player (firmware + KiCad 10 hardware)";

  inputs = {
    nixpkgs.url = "github:NixOS/nixpkgs/nixos-unstable";
    # ESP-IDF toolchain keeps its own pinned nixpkgs: following ours rebuilds
    # esptool against python3.14, whose ecdsa is marked insecure.
    esp-dev.url = "github:mirrexagon/nixpkgs-esp-dev";
  };

  outputs = { self, nixpkgs, esp-dev }:
    let
      system = "x86_64-linux";
      pkgs = import nixpkgs { inherit system; };
      esp = esp-dev.packages.${system};

      # KiCad 10.0.x (nixpkgs) with full symbol/footprint/3D libraries.
      kicad = pkgs.kicad;
      kicadLibs = kicad.passthru.libraries;

      # Python interpreter that can `import pcbnew` (KiCad's SWIG bindings).
      # Must be the same CPython that kicad-base was built against.
      kicadPython = pkgs.writeShellScriptBin "kicad-python" ''
        export PYTHONPATH=${kicad.base}/lib/${pkgs.python3.libPrefix}/site-packages''${PYTHONPATH:+:$PYTHONPATH}
        export KICAD10_FOOTPRINT_DIR=''${KICAD10_FOOTPRINT_DIR:-${kicadLibs.footprints}/share/kicad/footprints}
        export KICAD10_SYMBOL_DIR=''${KICAD10_SYMBOL_DIR:-${kicadLibs.symbols}/share/kicad/symbols}
        export KICAD10_3DMODEL_DIR=''${KICAD10_3DMODEL_DIR:-${kicadLibs.packages3d}/share/kicad/3dmodels}
        exec ${pkgs.python3}/bin/python3 "$@"
      '';

      edaEnv = ''
        export KICAD10_FOOTPRINT_DIR=${kicadLibs.footprints}/share/kicad/footprints
        export KICAD10_SYMBOL_DIR=${kicadLibs.symbols}/share/kicad/symbols
        export KICAD10_3DMODEL_DIR=${kicadLibs.packages3d}/share/kicad/3dmodels
      '';

      hostTools = with pkgs; [
        cmake
        ninja
        gcc
        gnumake
        python3
        ffmpeg       # generates synthetic MP3 test fixtures
        jq
        imagemagick  # renders/inspects board images
        poppler-utils # pdftotext for datasheet checks
        zip
        git
      ];

      edaTools = [ kicad kicadPython pkgs.freerouting ];
    in
    {
      devShells.${system} = {
        # Everything: firmware + EDA + host tests.
        default = pkgs.mkShell {
          name = "soundboard";
          packages = hostTools ++ edaTools ++ [ esp.esp-idf-esp32s3 ];
          shellHook = ''
            ${edaEnv}
            export SOUNDBOARD_ROOT=$PWD
            export IDF_COMPONENT_MANAGER=1
          '';
        };

        # Hardware only (smaller closure, no ESP-IDF).
        hardware = pkgs.mkShell {
          name = "soundboard-hw";
          packages = hostTools ++ edaTools;
          shellHook = edaEnv;
        };

        # CI design checks (ERC, DRC, schematic/PCB parity, schematic vs design.py).
        # kicad-small is the same KiCad without the multi-GB 3D model library,
        # which none of these checks need.
        ci = pkgs.mkShell {
          name = "soundboard-ci";
          packages = [ pkgs.kicad-small pkgs.python3 ];
          shellHook = ''
            # pcbnew bindings for scripts/check_dfm.py (built against this python3).
            export PYTHONPATH=${pkgs.kicad-small.base}/lib/${pkgs.python3.libPrefix}/site-packages
            export KICAD10_FOOTPRINT_DIR=${pkgs.kicad-small.passthru.libraries.footprints}/share/kicad/footprints
            export KICAD10_SYMBOL_DIR=${pkgs.kicad-small.passthru.libraries.symbols}/share/kicad/symbols
          '';
        };

        # CI previews (schematic PDF, 2D layout and 3D renders): the ci shell plus
        # the 3D model library (~407 MiB cached) and rsvg-convert for SVG -> PNG.
        ci-render = pkgs.mkShell {
          name = "soundboard-ci-render";
          packages = [ pkgs.kicad-small pkgs.librsvg ];
          shellHook = ''
            export KICAD10_FOOTPRINT_DIR=${pkgs.kicad-small.passthru.libraries.footprints}/share/kicad/footprints
            export KICAD10_SYMBOL_DIR=${pkgs.kicad-small.passthru.libraries.symbols}/share/kicad/symbols
            export KICAD10_3DMODEL_DIR=${pkgs.kicad-small.passthru.libraries.packages3d}/share/kicad/3dmodels
          '';
        };

        # Mechanical CAD. Python wheels are installed in enclosure/.venv.
        cad = pkgs.mkShell {
          name = "soundboard-cad";
          packages = with pkgs; [ python312 uv prusa-slicer ];
          shellHook = ''
            export LD_LIBRARY_PATH=${pkgs.lib.makeLibraryPath (with pkgs; [
              stdenv.cc.cc.lib expat zlib libglvnd libx11
            ])}''${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}
            export SOUNDBOARD_PRUSA_PROFILES=${pkgs.prusa-slicer}/share/PrusaSlicer/profiles/PrusaResearch.ini
          '';
        };

        # Host-side firmware unit tests only.
        test = pkgs.mkShell {
          name = "soundboard-test";
          packages = hostTools;
        };
      };

      formatter.${system} = pkgs.nixpkgs-fmt;
    };
}
