import React from 'react';
import { PerturbationStressTester as Backup2DP03 } from '../PerturbationStressTester';

// Preserve the exact 2D 3-column floorplan comparison as backup!
export const PerturbationComparison2DBackup: React.FC<{
  activeStep: number;
  onSelectStep: (s: number) => void;
}> = (props) => <Backup2DP03 {...props} />;
