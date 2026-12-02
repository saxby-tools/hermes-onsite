# Where the marble came from

`hermes-marble.png` is a generated picture. It is not a photograph
of a real statue, and no museum holds it.

It was made on Dec. 1 and 2, 2026 with the model FLUX.2 klein 4B, in
the app Draw Things on a Mac, in three steps. Nothing was painted by
hand.

## 1. The first picture

A picture of 1024 by 1024 pixels from this prompt, at seed 504, in
four steps:

> Museum catalogue photograph of an ancient Greek marble statue in the
> style of the Hermes of Praxiteles, 4th century BC, the whole figure
> from head to feet: the god Hermes, the Roman Mercury, as an
> idealised athletic young man with short curly hair and a calm face.
> On his head sits a smooth round helmet with two small bird wings
> fixed to its sides, one above each ear. These two small helmet wings
> are his only wings: his back and shoulders are bare, smooth and
> wingless. He is heroically nude except for a mantle draped over one
> shoulder and across his lap, and wears sandals with a tiny wing at
> each ankle and around his hips. He stands in a relaxed contrapposto
> pose, leaning on a tree trunk. On his left forearm he carries an
> open laptop computer carved from the same marble, with a keyboard of
> small square keys and a thin flat screen lid, and he types on it
> with his right hand while looking down at its screen. Soft, lifelike
> modelling of the body in the manner of Praxiteles, polished white
> Parian marble with fine weathering, small chips and one hairline
> crack. Hard raking light from the upper left, deep black shadows.
> The marble is large and fills most of the picture, on a pure solid
> black background with an even black margin on every side. Black and
> white photograph, sharp focus, high contrast. No text, no labels, no
> stand, no plinth, no frame, no border.

## 2. Larger, with the hands recarved

The statue was cropped out of that picture, from 235 to 918 pixels
across, and enlarged to 1024 by 1536. The model then edited it, at
full strength, in eight steps, at seed 716:

> The same black and white museum photograph of the same marble
> statue, sharper and in finer detail. Recarve only the two hands at
> the laptop: the right hand rests on the keyboard with five slender,
> separate fingers; the left hand holds the laptop from underneath
> with a clear thumb and four fingertips at its front edge. Keep the
> face, the winged helmet, the body, the drapery, the laptop, the tree
> trunk, the lighting and the pure black background exactly as they
> are.

## 3. One hand too many

The statue still had a hand on the keyboard that belonged to no arm.
The model edited the picture once more, the same way, at seed 801:

> The same black and white museum photograph of the same marble
> statue. Remove the hand that rests on the laptop's keyboard: that
> hand belongs to no arm. The keyboard is now bare, with every key
> visible and nothing touching it. The statue has exactly two hands:
> his right arm hangs straight down at his side with its hand by his
> hip, and his left hand holds the laptop from underneath. Keep the
> face, the winged helmet, the body, the drapery, the laptop's screen,
> the tree trunk, the lighting and the pure black background exactly
> as they are.

The result was saved in grey as `hermes-marble.png`.
`make-art.py` reads it and draws every picture from it.
