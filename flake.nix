{
  description = "My NIX configuration";

  inputs = {
    nixpkgs.url = "github:nixos/nixpkgs/nixos-unstable";
    flake-parts.url = "github:hercules-ci/flake-parts";
    flake-compat.url = "https://flakehub.com/f/edolstra/flake-compat/1.tar.gz";
  };

  outputs = inputs @ {
    self,
    flake-parts,
    ...
  }:
    flake-parts.lib.mkFlake {inherit inputs;}
    {
      systems = [
        "i686-linux"
        "x86_64-linux"
        "aarch64-linux"
        "x86_64-darwin"
        "aarch64-darwin"
      ];

      perSystem = {
        pkgs,
        config,
        ...
      }: let
        testInputs = [
          pkgs.zsh
          pkgs.gitMinimal
          pkgs.gitstatus
          (pkgs.python3.withPackages (p: [p.pytest p.pexpect]))
        ];
      in {
        packages = {
          zsh-zk = pkgs.callPackage ./nix/package.nix {};
          default = config.packages.zsh-zk;
        };

        devShells.default = pkgs.mkShellNoCC {
          packages = testInputs ++ [pkgs.just];
          ZK_TEST_GITSTATUS = "${pkgs.gitstatus}";
        };

        checks = {
          package = config.packages.zsh-zk;
        } // pkgs.lib.optionalAttrs pkgs.stdenv.isLinux {
          tests =
            pkgs.runCommand "zk-tests" {
              nativeBuildInputs = testInputs;
              ZK_TEST_GITSTATUS = "${pkgs.gitstatus}";
            } ''
              cp -r ${./.} src && chmod -R u+w src && cd src
              export HOME=$TMPDIR PYTHONDONTWRITEBYTECODE=1
              pytest -p no:cacheprovider
              touch $out
            '';
        };
      };

      flake = let
        flakePackages = self.packages;
      in {
        nixosModules.default = import ./nix/nixos-module.nix {inherit flakePackages;};
        hmModules.default = import ./nix/hm-module.nix {inherit flakePackages;};
      };
    };
}
