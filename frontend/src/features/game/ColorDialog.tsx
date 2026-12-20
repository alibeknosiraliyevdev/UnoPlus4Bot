import { COLOR_VALUES, Shape } from "../../components/Card";
import { Dialog } from "../../components/Dialog";
import { COLOR_NAMES } from "../../services/texts";
import { COLORS, type Color } from "../../types/api";

interface Props {
  onChoose: (color: Color) => void;
  onClose?: () => void;
}

export function ColorDialog({ onChoose, onClose }: Props) {
  return (
    <Dialog title="Rangni tanlang" onClose={onClose}>
      <div className="grid grid-cols-2 gap-3">
        {COLORS.map((color) => (
          <button
            key={color}
            type="button"
            onClick={() => onChoose(color)}
            className={`flex flex-col items-center gap-2 rounded-xl p-4 font-semibold ${color === "yellow" ? "text-ink" : "text-white"}`}
            style={{ background: COLOR_VALUES[color] }}
          >
            <Shape color={color} className="w-12 opacity-40" />
            {COLOR_NAMES[color]}
          </button>
        ))}
      </div>
    </Dialog>
  );
}
