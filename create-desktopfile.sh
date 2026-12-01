#!/bin/bash

DESKTOP_DIR=$(xdg-user-dir DESKTOP)
DESKTOP_FILE="$DESKTOP_DIR/MiceStTM.desktop"

cat << 'EOF' > "$DESKTOP_FILE"
[Desktop Entry]
Version=1.0
Type=Application
Name=MiceStTM
Comment=start MiceStTM Speechrecognition
Exec=/opt/micesttm/speechrecognition/MiceStTM.sh
Icon=/opt/micesttm/Icons/MiceSTTM-red.png
Terminal=false
Categories=Utility;Application;
Name[]=MiceStTM
EOF

chmod +x "$DESKTOP_FILE"

if command -v gio &> /dev/null; then
    gio set "$DESKTOP_FILE" metadata::trusted true
fi
