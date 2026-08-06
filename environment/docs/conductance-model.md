# Conductance model

Each resistor on bench `en-bridge-7` is characterised by a calibrated magnitude,
the unit family the instrument read it in, the temperature it was read at, and its
temperature coefficient. Two conductances follow from that record: the reference
conductance, and the operating conductance the network actually runs at.

## Reference conductance

The reference conductance `g_ref` is the calibrated magnitude expressed in
siemens. The instrument reports in one of three families:

| `unit` | `value` is | `g_ref` (siemens) |
|---|---|---|
| `uS` | conductance in micro-siemens | `value / 1e6` |
| `mS` | conductance in milli-siemens | `value / 1e3` |
| `mohm` | resistance in milli-ohms | `1000 / value` |

The `mohm` family is a resistance, so it inverts: a 250 mΩ resistor is a 4 S
conductance. Reading a resistance as though it were a conductance is the classic
way to get every `mohm` resistor wrong by orders of magnitude.

## Operating conductance

Conductance drifts with temperature. A resistor calibrated at `temp_k` with
temperature coefficient `alpha_ppm` (parts per million per kelvin) presents, at
the reference temperature `reference_k` from `/app/spec/network-spec.json`, an
operating conductance

    g = g_ref / ( 1 + alpha_ppm * 1e-6 * (temp_k - reference_k) )

The temperature correction raises resistance (lowers conductance) for a positive
coefficient measured above the reference temperature, and vice versa. The steady
state runs on the operating conductance `g`; the reference conductance is only an
intermediate.

## Parallel resistors

Two junctions bridged by more than one in-service resistor are in parallel, so
their operating conductances add — a junction's coupling to a neighbour is the
sum of `g` over every in-service resistor between them. Decommissioned resistors
are open circuits and contribute nothing.
