import React from 'react';
import type { Meta, StoryObj } from '@storybook/nextjs-vite';
import dynamic from 'next/dynamic';
import type { DockingViewerProps } from '@ai-rxos/ui/DockingViewer';
// Dynamically import to avoid SSR errors
const DockingViewerDynamic = dynamic(
  () => import('@ai-rxos/ui/DockingViewer').then((mod) => mod.DockingViewer),
  { ssr: false, loading: () => <div className="h-[500px] w-full flex items-center justify-center bg-black rounded-md text-white/50">Initializing 3D Viewer...</div> }
);

const DockingViewerComponent =
  DockingViewerDynamic as React.ComponentType<DockingViewerProps>;

const meta: Meta<DockingViewerProps> = {
  title: 'Scientific/DockingViewer',
  render: (args) => <DockingViewerComponent {...args} />,
  parameters: {
    layout: 'padded',
  },
  tags: ['autodocs'],
};

export default meta;
type Story = StoryObj<DockingViewerProps>;

export const Default: Story = {
  args: {
    pdbUrl: 'https://models.rcsb.org/1iep.bcif', // Example URL for Imatinib bound to ABL kinase
    width: '100%',
    height: '500px',
  },
};
