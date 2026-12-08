import React, { useState } from 'react';
import { Layout, type PageKey } from './components/Layout';
import { DataCollectionPage } from './pages/DataCollectionPage';
import { DataQualityPage } from './pages/DataQualityPage';
import { IndexAnalysisPage } from './pages/IndexAnalysisPage';
import { MethodologyPage } from './pages/MethodologyPage';
import { OutlierSensitivityPage } from './pages/OutlierSensitivityPage';
import { OverviewPage } from './pages/OverviewPage';
import { RouteAnalysisPage } from './pages/RouteAnalysisPage';
import type { SourceScope } from './types/api';

export const App: React.FC = () => {
  const [activePage, setActivePage] = useState<PageKey>('overview');
  const [sourceScope, setSourceScope] = useState<SourceScope>('real_combined');

  return (
    <Layout
      activePage={activePage}
      onNavigate={setActivePage}
      sourceScope={sourceScope}
      onSourceScopeChange={setSourceScope}
    >
      {activePage === 'overview' && (
        <OverviewPage
          sourceScope={sourceScope}
          onNavigateCollection={() => setActivePage('collection')}
        />
      )}
      {activePage === 'routes' && <RouteAnalysisPage sourceScope={sourceScope} />}
      {activePage === 'index' && <IndexAnalysisPage sourceScope={sourceScope} />}
      {activePage === 'collection' && <DataCollectionPage />}
      {activePage === 'quality' && <DataQualityPage sourceScope={sourceScope} />}
      {activePage === 'sensitivity' && <OutlierSensitivityPage sourceScope={sourceScope} />}
      {activePage === 'methodology' && <MethodologyPage />}
    </Layout>
  );
};

export default App;
