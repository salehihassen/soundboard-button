{
  description = "Soundboard button: ESP32-S3 microSD MP3 player (firmware + KiCad 10 hardware)";

  inputs = {
    nixpkgs.url = "github:NixOS/nixpkgs/nixos-unstable";
    esp-dev = {
      url = "github:mirrexagon/nixpkgs-esp-dev";
      inputs.nixpkgs.follows = "nixpkgs";
    };
  };

  outputs = { self, nixpkgs, esp-dev }:
    let
      system = "x86_64-linux";
      pkgs = import nixpkgs { inherit system; };
      esp = esp-dev.packages.${system};

      # Python module ships inside the kicad package (see KICAD_PYTHON).
      kicad = pkgs.kicad;

      hostTools = with pkgs; [
        cmake
        ninja
        gcc
        gnumake
        python3
        ffmpeg       # generates synthetic MP3 test fixtures
        jq
        imagemagick  # renders/inspects board images
        gerbv        # independent Gerber viewer
      ];

      edaTools = [ kicad pkgs.freerouting pkgs.jdk21_headless ];
    in
    {
      devShells.${system} = {
        # Everything: firmware + EDA + host tests.
        default = pkgs.mkShell {
          name = "soundboard";
          packages = hostTools ++ edaTools ++ [ esp.esp-idf-esp32s3 ];
          shellHook = ''
            export KICAD_PYTHON=${kicad}/bin/python3
            export SOUNDBOARD_ROOT=$PWD
            export IDF_COMPONENT_MANAGER=1
          '';
        };

        # Hardware only (smaller closure, no ESP-IDF).
        hardware = pkgs.mkShell {
          name = "soundboard-hw";
          packages = hostTools ++ edaTools;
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
