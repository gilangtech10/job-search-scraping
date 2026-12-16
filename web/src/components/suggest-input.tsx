import { Autocomplete } from "@base-ui/react/autocomplete"
import { XIcon, type LucideIcon } from "lucide-react"

import { InputGroup, InputGroupAddon, InputGroupButton, InputGroupInput } from "@/components/ui/input-group"

/**
 * Isian teks bebas dengan saran (kata kunci, lokasi). Memakai Autocomplete Base UI agar
 * teks yang diketik tetap dipakai walau tidak ada di daftar saran.
 */
export function SuggestInput({ id, items, value, onChange, placeholder, icon: Icon, disabled }: {
  id?: string
  items: string[]
  value: string
  onChange: (value: string) => void
  placeholder: string
  icon: LucideIcon
  disabled?: boolean
}) {
  return (
    <Autocomplete.Root items={items} value={value} onValueChange={(next) => onChange(next)} limit={40} openOnInputClick>
      <InputGroup className="w-full">
        <Autocomplete.Input id={id} placeholder={placeholder} disabled={disabled} render={<InputGroupInput />} />
        <InputGroupAddon>
          <Icon />
        </InputGroupAddon>
        {value && !disabled ? (
          <InputGroupAddon align="inline-end">
            <InputGroupButton size="icon-xs" variant="ghost" aria-label="Hapus" onClick={() => onChange("")}>
              <XIcon />
            </InputGroupButton>
          </InputGroupAddon>
        ) : null}
      </InputGroup>
      <Autocomplete.Portal>
        <Autocomplete.Positioner sideOffset={6} align="start" className="isolate z-50">
          <Autocomplete.Popup className="max-h-(--available-height) w-(--anchor-width) origin-(--transform-origin) overflow-hidden rounded-lg bg-popover text-popover-foreground shadow-md ring-1 ring-foreground/10 duration-100 data-open:animate-in data-open:fade-in-0 data-open:zoom-in-95 data-closed:animate-out data-closed:fade-out-0 data-closed:zoom-out-95 data-empty:hidden">
            <Autocomplete.List className="max-h-72 scroll-py-1 overflow-y-auto overscroll-contain p-1">
              {(item: string) => (
                <Autocomplete.Item
                  key={item}
                  value={item}
                  className="flex cursor-default items-center rounded-md px-2 py-1.5 text-sm outline-hidden select-none data-highlighted:bg-accent data-highlighted:text-accent-foreground"
                >
                  {item}
                </Autocomplete.Item>
              )}
            </Autocomplete.List>
          </Autocomplete.Popup>
        </Autocomplete.Positioner>
      </Autocomplete.Portal>
    </Autocomplete.Root>
  )
}
