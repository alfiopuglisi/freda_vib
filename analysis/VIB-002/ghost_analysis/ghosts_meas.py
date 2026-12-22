import sys, numpy as np
from astropy.io import fits
from scipy import ndimage as nd
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
d = fits.getdata(sys.argv[1]).astype(float); m = d.mean(0)
# column background from rows far from the spot
bg = np.median(np.r_[m[20:80], m[160:240]], axis=0)
b = m - bg[None, :]
b -= np.median(b)
y0, x0 = 116.5, 160.9
print('main peak', b.max(), np.unravel_index(b.argmax(), b.shape))
# profile along the row band
band = b[110:124].sum(0)
for x in range(140, 240): print(x, round(band[x]))
np.save('b.npy', b)
fig, ax = plt.subplots(2, 1, figsize=(10, 8))
ax[0].imshow(np.arcsinh(b[86:147, 130:250]/50), origin='lower', extent=(129.5, 249.5, 85.5, 146.5)); ax[0].set_title('bg-subtracted mean, asinh')
ax[1].semilogy(np.arange(130, 250), np.clip(band[130:250], 1, None)); ax[1].grid(); ax[1].set_xlabel('x px')
fig.savefig('ghost_meas.png', dpi=90)
