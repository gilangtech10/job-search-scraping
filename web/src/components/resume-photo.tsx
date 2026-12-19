import * as React from "react"
import { ImageUpIcon, TrashIcon } from "lucide-react"

import { Button } from "@/components/ui/button"
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog"
import { Field, FieldDescription, FieldLabel } from "@/components/ui/field"
import { toast } from "@/components/ui/toast"

/** Ukuran foto tersimpan: 3:4, cukup tajam untuk cetak 33 × 44 mm. */
const WIDTH = 480
const HEIGHT = 640
const MAX_FILE = 15_000_000

type Crop = { zoom: number; x: number; y: number }
const CENTER: Crop = { zoom: 1, x: 50, y: 30 }
const CONTROLS: { key: keyof Crop; label: string; min: number; max: number; step: number }[] = [
  { key: "zoom", label: "Perbesar", min: 1, max: 3, step: 0.02 },
  { key: "x", label: "Geser mendatar", min: 0, max: 100, step: 1 },
  { key: "y", label: "Geser tegak", min: 0, max: 100, step: 1 },
]

function draw(canvas: HTMLCanvasElement, image: ImageBitmap, crop: Crop) {
  const context = canvas.getContext("2d")
  if (!context) return
  const scale = Math.max(WIDTH / image.width, HEIGHT / image.height) * crop.zoom
  const width = image.width * scale
  const height = image.height * scale
  context.fillStyle = "#ffffff"
  context.fillRect(0, 0, WIDTH, HEIGHT)
  context.imageSmoothingQuality = "high"
  context.drawImage(image, ((WIDTH - width) * crop.x) / 100, ((HEIGHT - height) * crop.y) / 100, width, height)
}

function CropDialog({ image, onClose, onSave }: { image: ImageBitmap; onClose: () => void; onSave: (photo: string) => void }) {
  const [crop, setCrop] = React.useState(CENTER)
  const [canvas, setCanvas] = React.useState<HTMLCanvasElement | null>(null)
  React.useEffect(() => {
    if (canvas) draw(canvas, image, crop)
  }, [canvas, image, crop])
  return (
    <Dialog open onOpenChange={(open) => !open && onClose()}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>Atur foto</DialogTitle>
          <DialogDescription>Foto dipotong 3:4 seperti pasfoto. Pastikan wajah terlihat utuh.</DialogDescription>
        </DialogHeader>
        <canvas ref={setCanvas} width={WIDTH} height={HEIGHT} aria-label="Pratinjau foto" role="img" className="mx-auto w-48 rounded-md ring-1 ring-foreground/10" />
        {CONTROLS.map(({ key, label, ...range }) => (
          <Field key={key}>
            <FieldLabel htmlFor={`photo-${key}`}>{label}</FieldLabel>
            <input
              id={`photo-${key}`} type="range" {...range} value={crop[key]} className="w-full accent-primary"
              onChange={(e) => setCrop({ ...crop, [key]: Number(e.target.value) })}
            />
          </Field>
        ))}
        <DialogFooter>
          <Button variant="ghost" onClick={onClose}>Batal</Button>
          <Button onClick={() => canvas && onSave(canvas.toDataURL("image/jpeg", 0.88))}>Pakai foto</Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}

/** Foto opsional. Dipotong dan diperkecil di peramban, jadi berkas aslinya tidak ikut tersimpan. */
export function PhotoField({ photo, onChange }: { photo: string; onChange: (photo: string) => void }) {
  const input = React.useRef<HTMLInputElement>(null)
  const [image, setImage] = React.useState<ImageBitmap | null>(null)

  async function pick(file: File) {
    if (file.size > MAX_FILE) {
      toast.add({ title: "Ukuran foto maksimal 15 MB", type: "warning" })
      return
    }
    try {
      setImage(await createImageBitmap(file))
    } catch {
      toast.add({ title: "Foto tidak bisa dibaca", description: "Gunakan berkas JPG, PNG, atau WebP.", type: "error" })
    }
  }

  return (
    <Field>
      <FieldLabel>Foto (opsional)</FieldLabel>
      <div className="flex items-center gap-3">
        {photo ? <img src={photo} alt="Foto CV" className="h-20 w-15 shrink-0 rounded-md object-cover ring-1 ring-foreground/10" /> : null}
        <div className="flex min-w-0 flex-col gap-2">
          <div className="flex flex-wrap gap-2">
            <Button variant="outline" size="sm" onClick={() => input.current?.click()}>
              <ImageUpIcon data-icon="inline-start" />
              {photo ? "Ganti foto" : "Pilih foto"}
            </Button>
            {photo ? (
              <Button variant="ghost" size="sm" onClick={() => onChange("")}>
                <TrashIcon data-icon="inline-start" />
                Hapus foto
              </Button>
            ) : null}
          </div>
          <FieldDescription>Sertakan bila diminta perusahaan. Beberapa perusahaan justru meminta CV tanpa foto.</FieldDescription>
        </div>
        <input
          ref={input} type="file" accept="image/jpeg,image/png,image/webp" className="sr-only" tabIndex={-1} aria-label="Berkas foto"
          onChange={(e) => {
            const file = e.target.files?.[0]
            if (file) pick(file)
            e.target.value = ""
          }}
        />
      </div>
      {image ? (
        <CropDialog
          image={image}
          onClose={() => setImage(null)}
          onSave={(value) => {
            onChange(value)
            setImage(null)
          }}
        />
      ) : null}
    </Field>
  )
}
