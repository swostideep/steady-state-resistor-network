# Steady-state potential model

With the terminals held at fixed potentials and the source currents injected, the
network settles to a steady state set by Kirchhoff's current law. The reading
reports each junction's potential in volts, each resistor's current in amperes,
and each resistor's dissipated power in watts. Conductances are the operating
conductances from `/app/docs/conductance-model.md`.

## Boundary conditions

Two kinds of boundary condition come from `/app/spec/network-spec.json`:

- **Terminals** are junctions pinned to a fixed potential. Their potential does
  not move.
- **Sources** inject a fixed current (amperes) into a junction — positive current
  flows in, negative flows out. A junction with no source injects nothing.

## Kirchhoff's law at a free node

At steady state no charge accumulates, so for every non-terminal junction `v` the
resistor currents leaving it balance the current injected there. With `V` the node
potentials, `g(v,u)` the total conductance between `v` and each neighbour `u`, and
`I(v)` the injected source current (zero where there is no source):

    sum over neighbours u of  g(v,u) * (V(u) - V(v))  +  I(v)  =  0

which rearranges to

    V(v)  =  ( I(v) + sum over u of g(v,u) * V(u) )  /  ( sum over u of g(v,u) )

## Solving by relaxation

Solve the free-node equations by Jacobi relaxation. Hold every terminal at its
pinned potential throughout, and seed the injected current at each source node.
Initialise every free node to `0 V`. Then, for **exactly the iteration count in
the spec** — not to a convergence tolerance, and not fewer — recompute every free
node from the previous iterate's neighbour potentials plus its injection:

    V_next(v) = ( I(v) + sum over u of g(v,u) * V_prev(u) ) / ( sum over u of g(v,u) )

Every free node updates from the same previous iterate within a sweep. The fixed
sweep count is part of the published reading: readings are compared across bench
sessions, so a fixed count keeps successive sessions on the same footing.

A junction not galvanically connected to any terminal is **floating** — nothing
pins it, so it holds at `0 V`. That falls straight out of the relaxation: with no
terminal in its connected group and a zero start, its potential never leaves zero.

## Currents and power

Once the potentials are fixed, the current a resistor carries from `a` to `b` and
the power it dissipates are

    i = g * (V(a) - V(b))
    P = g * (V(a) - V(b))^2

Parallel resistors each carry their own current and dissipate their own power.
Report potentials, currents and power at full double precision — no rounding.
