import {expect, test} from '@playwright/test';

test('landing, demo selection, comparison, sharing, saving and deletion', async ({page}, info) => {
  const errors = [];
  page.on('pageerror', error => errors.push(error.message));
  await page.addInitScript(() => {
    Object.defineProperty(navigator,'share',{value:async payload => { window.sharedRoute = payload.text; }, configurable:true});
  });
  await page.goto('/');
  await expect(page.getByRole('heading',{level:1})).toContainText(/Every step/i);
  await expect(page.getByText(/DEMONSTRATION MODE/)).toBeVisible();
  await page.screenshot({path:info.outputPath('landing.png'), animations:'disabled'});
  await page.getByRole('link',{name:'Explore Safe Routes'}).click();
  await expect(page.getByText(/DEMONSTRATION MODE/)).toBeVisible();
  await expect(page.locator('.route-card')).toHaveCount(3);
  await page.screenshot({path:info.outputPath('dashboard.png'), animations:'disabled'});
  await page.getByRole('button',{name:/Route 2/}).first().click();
  await expect(page.locator('.route-card.chosen')).toContainText('Route 2');
  await page.getByRole('switch',{name:'Night Safety Mode'}).click();
  await expect(page.getByRole('switch',{name:'Night Safety Mode'})).toHaveAttribute('aria-checked','true');
  await expect(page.getByText('Unknown lighting',{exact:true})).toBeVisible();
  const lighting = page.locator('.factor').filter({hasText:'Street lighting'});
  await lighting.locator('summary').click();
  await expect(lighting.getByText('40%',{exact:true})).toBeVisible();
  await lighting.locator('summary').click();
  await page.locator('.planner-options summary').click();
  await page.locator('#preference').focus();
  await page.keyboard.press('End');
  await expect(page.locator('#preference')).toHaveValue('1');
  await page.getByRole('button',{name:'Compare routes'}).click();
  await expect(page.getByRole('table')).toBeVisible();
  await page.getByRole('button',{name:'Share route 1'}).click();
  await expect(page.getByRole('dialog')).toContainText('Illustrative route snapshot');
  await page.getByRole('button',{name:'Share summary'}).click();
  await expect.poll(() => page.evaluate(() => window.sharedRoute)).toContain('Illustrative route snapshot');
  await page.getByRole('button',{name:'Save route 1'}).click();
  await expect(page.getByText('Route saved to this browser session.')).toBeVisible();
  await page.getByRole('link',{name:'Saved Routes'}).click();
  await expect(page.getByText(/Originally analysed/)).toBeVisible();
  await page.getByRole('link',{name:'Reanalyse route'}).click();
  await expect(page.locator('.route-card')).toHaveCount(3);
  await page.getByRole('link',{name:'Saved Routes'}).click();
  await page.getByRole('button',{name:/Delete Juniper/}).click();
  await expect(page.getByText('No saved routes yet')).toBeVisible();
  expect(errors).toEqual([]);
});

test('submitted place search, denied permission and provider errors', async ({page}) => {
  await page.addInitScript(() => Object.defineProperty(navigator,'geolocation',{
    value:{getCurrentPosition(_success,error){error({code:1});}}, configurable:true
  }));
  await page.goto('/routes');
  await expect(page.locator('.route-card')).toHaveCount(3);
  const origin = page.getByLabel('Starting point',{exact:true});
  const destination = page.getByLabel('Destination',{exact:true});
  await origin.fill('Aster'); await origin.press('Enter');
  await page.getByRole('button',{name:/Aster Commons Garden/}).click();
  await destination.fill('Juniper'); await destination.press('Enter');
  await page.getByRole('button',{name:/Juniper Library West/}).click();
  await page.getByRole('button',{name:'Find walking routes'}).click();
  await expect(page.locator('.route-card').first()).toBeVisible();
  await page.getByRole('button',{name:'Use my current location'}).click();
  await expect(page.getByText(/permission was denied/)).toBeVisible();
  await page.route('**/api/routes', route => route.fulfill({status:503, json:{success:false,error:{
    code:'PROVIDER_UNAVAILABLE',message:'Walking data is temporarily unavailable.'}}}));
  await page.getByRole('button',{name:'Find walking routes'}).click();
  await expect(page.getByRole('alert')).toContainText('Walking data is temporarily unavailable.');
});

test('360px layout, planner controls, community report and emergency call link', async ({page}, info) => {
  await page.addInitScript(() => {
    Object.defineProperty(navigator,'geolocation',{value:{getCurrentPosition(success) {
      success({coords:{longitude:77.59,latitude:12.97}});
    }}, configurable:true});
    Object.defineProperty(navigator,'share',{value:async payload => { window.sharedLocation = payload.text; }, configurable:true});
  });
  await page.setViewportSize({width:360,height:810});
  await page.goto('/routes');
  await expect(page.locator('.route-card')).toHaveCount(3);
  await expect.poll(() => page.evaluate(() => document.documentElement.scrollWidth)).toBe(360);
  await page.screenshot({path:info.outputPath('dashboard-360px.png'), animations:'disabled'});
  await page.getByRole('button',{name:'Collapse planner'}).click();
  await expect(page.getByRole('button',{name:'Expand planner'})).toBeVisible();
  await expect(page.getByRole('button',{name:'Find walking routes'})).toBeHidden();
  await page.getByRole('button',{name:'Show route analysis'}).click();
  await expect(page.getByRole('heading',{name:'Route analysis'})).toBeVisible();
  await page.getByRole('button',{name:'Open navigation'}).click();
  await page.getByRole('link',{name:'Report a Spot'}).click();
  await page.locator('.leaflet-shell').click({position:{x:145,y:155}});
  await expect(page.getByLabel('Report location')).toHaveValue(/12\.97\d*, 77\.59\d*/);
  await page.getByLabel('Category').selectOption('Broken streetlight');
  await page.getByLabel(/Description/).fill('Lamp beside the library walkway.');
  await page.getByRole('button',{name:'Submit report'}).click();
  await expect(page.getByText('Pending · Unverified community report')).toBeVisible();
  await page.getByRole('link',{name:'Emergency',exact:true}).click();
  await expect(page.getByRole('link',{name:'Call 112'})).toHaveAttribute('href','tel:112');
  await expect(page.getByText('SafeStride does not automatically dispatch emergency services.')).toBeVisible();
  await page.getByRole('button',{name:'Use my current location'}).click();
  await expect(page.getByText('12.97000, 77.59000')).toBeVisible();
  await expect(page.getByRole('button',{name:'Share location'})).toBeDisabled();
  await page.getByRole('checkbox',{name:/copy or share my precise location/}).check();
  await page.getByRole('button',{name:'Share location'}).click();
  await expect.poll(() => page.evaluate(() => window.sharedLocation)).toContain('12.97000, 77.59000');
  await expect.poll(() => page.evaluate(() => document.documentElement.scrollWidth)).toBe(360);
});
