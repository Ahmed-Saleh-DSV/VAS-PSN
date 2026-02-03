{ pkgs }: {
  deps = [
    pkgs.postgresql
    pkgs.libGL
    pkgs.glib
    pkgs.zlib
    pkgs.libglvnd
    pkgs.zbar
  ];
}